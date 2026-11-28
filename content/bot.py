"""content/bot.py — fake players that wander, chop, fight and look around.

Drop this file in and restart. load_plugins("content", bus, server)
walk_packages the whole tree, so BotScript is discovered and the
@command decorators register themselves. Zero edits to existing files.

Bots are deliberately NOT in server._players. They are driven from the
"player_tick" event, which fires inside PlayerMainProcess.process — i.e.
after npcMain and before PlayerPostTickProcess.update_protocol_info and
registry.prepare(). That is exactly the window in which another entity's
position and extended info must be set for observers to encode it.

Staying out of _players means we never touch build_tick_packets (no 40KB
JagBuf, no per-packet log spam) or PlayerLogoutProcess (bots are never
persisted).

v2: equipment goes through the real _update_appearance, so hidden_wearpos
is populated and armour stops clipping through the identkit body.

v3: bots run the REAL interaction processor instead of bare movement, so
every activity is a genuine player action:
  * attack      → interaction_ops.start_npc_attack (the same
                  InteractionState an Attack click builds)
  * chop/mine   → InteractionDispatcher._handle_locobj (the same call
                  the OPLOC packet path makes)
  * combat init → combat_system.init_session, with the world-wide NPC
                  target reset it performs snapshotted and undone
Plus purposeful movement — walk somewhere, arrive, idle — instead of a
drunk walk, and a run/walk mix.

Bots never set facing explicitly. OSRS derives a player's angle from the
movement bitcodes and from interaction face-locks, so process_movement
and the combat handler already produce correct facing; anything added on
top only fights them for the single FACE extended-info slot.

ponytail: no BotManager, no behaviour tree, no PvP.
"""
import logging
import random

from api.cheat.commands import CommandError, command, _msg
from api.combat.combat_formulas.combat_formulas import combat_level
from api.inv_plugin.combat_equipment_ops import _update_appearance
from api.player.player import Player
from api.player_output.interfaces import InterfaceState
from api.parsers.sym_resolve import _load_seq_ids
from api.stats.stats import STAT_HITPOINTS, xp_for_level
from engine.events.event_bus import PluginScript
from engine.game.inv import INV_INVENTORY, INV_WORN, get_inv
from engine.game.varbits import PlayerVarps
from engine.interact.interaction_ops import start_npc_attack
from engine.interact.interaction_processor import process_interaction
from net.player_info import PlayerInfoState

logger = logging.getLogger("rsprox.bot")

# ponytail: fixed high block. allocate_player_index counts up from 1 and
# wraps at 2047, so real players won't reach here in a session.
BOT_INDEX_BASE = 1900

# Gathering verbs only. Doors, ladders and banks are deliberately absent:
# they move the bot between planes/regions, and nothing here reloads
# collision for a bot that walked off the loaded map.
IDLE_LOC_OPS = ("chop down", "mine", "fish", "net", "cut", "search")

EMOTE_NAMES = ("emote_cheer", "emote_wave", "emote_dance", "emote_think",
               "emote_clap", "emote_yes", "emote_no")
CHATTER = ("selling gf", "lol", "any1 wanna pk?", "nice gear", "wc lvl?",
           "trade me", "buying feathers 5gp", "gl", "cya")
GREETINGS = ("hi", "hey", "yo", "wass up", "hello m8")

IDLE_MIN, IDLE_MAX = 4, 40      # ticks spent standing still between actions
EMOTE_CHANCE = 0.02
CHAT_CHANCE = 0.01
GREET_CHANCE = 0.05
NPC_SEARCH_RANGE = 8
PLAYER_NOTICE_RANGE = 12

_BOTS = []
_EMOTE_SEQS = []


class _Null:
    """Stands in for both writer and packet_writer. Bots have no socket,
    but movement/combat/interaction handlers write unconditionally."""
    packet_count = 0

    def send_raw(self, *a, **kw):
        return b""

    def write(self, *a, **kw):
        pass

    async def drain(self):
        pass


_NULL = _Null()


# ---------------------------------------------------------------------------
# Spawn
# ---------------------------------------------------------------------------

def _init_combat(server, bot, level):
    """Real combat init. init_session resets target_index/escaping on EVERY
    npc in the world (combat.py:441) — fine at login when there is one
    player, destructive when a bot spawns mid-fight. Snapshot and undo."""
    world = server.npc_world
    snap = [(n, n.target_index, n.escaping, n.blocked_ticks)
            for n in world.npcs.values()]

    bot.varps = PlayerVarps(server.varbit_store)
    bot.ui = InterfaceState()
    server.combat_system.init_session(bot)

    for n, target, escaping, blocked in snap:
        n.target_index, n.escaping, n.blocked_ticks = target, escaping, blocked

    for stat_id in bot.stats:
        bot.stats[stat_id] = [level, xp_for_level(level) * 100]
    bot.max_hp = bot.stats[STAT_HITPOINTS][0]
    bot.hp = bot.max_hp
    bot.player_info_state.combat_level = combat_level(bot.stats)
    # com_mode. Stance 0 is the weapon's first combat option, which is a
    # valid attack style for every category; resolve_attack_type packs
    # four stances per category and 1 is not guaranteed to be the type
    # you want on a powered staff.
    bot.varps.set_varp(43, 0)


def equip_bot(server, bot, worn_slots):
    """Fill the bot's inv-94 and rebuild appearance through the real player
    path. _update_appearance sets worn_objs AND hidden_wearpos (the identkit
    slots a worn item's wearpos2/wearpos3 suppress); skip it and the client
    draws the body part underneath the armour."""
    inv = get_inv(bot, INV_WORN)        # also caches bot.worn
    for wp in range(12):
        inv[wp] = worn_slots[wp] if wp < len(worn_slots) else None
    _update_appearance(server.combat_system.equip_ctx, bot)


def _charge_everything(server, bot):
    """Fill every registered charge pool. Bots can't charge a weapon —
    that's a count-dialog flow (tumekens_charging.py) needing a client —
    so an uncharged staff fails attempt_detract_weapon on the first swing:
    reduce_worn_charges swaps the worn obj to the uncharged variant and
    stop_combat fires (obj_charges.py:208-221).

    ponytail: reads ObjChargeManager._varobjs directly. There's no public
    accessor for the registered names, and adding one would mean editing
    obj_charges.py.
    """
    mgr = getattr(getattr(server, "combat_charges", None), "manager", None)
    if mgr is None:
        return
    # Cap is the varobj bit range (32767 for tumeken_charges bits 0-14),
    # above the item's real 20k max — 10k is plenty and stays in bounds.
    bot.obj_charges = {name: min(cap, 10_000)
                       for name, cap in mgr._varobjs.items()}


def _scan_locs(server, x, z, level, radius):
    """One-off scan of map_loader.loc_angles for gatherable locs in range.
    Done at spawn, not per tick — loc_angles holds every placed loc on
    every loaded mapsquare."""
    defs = server.entity_defs.locs
    out = []
    for (lx, lz, ll, loc_id) in server.map_loader.loc_angles:
        if ll != level or abs(lx - x) > radius or abs(lz - z) > radius:
            continue
        d = defs.get(loc_id)
        if d is None or not d.ops:
            continue
        for op, text in d.ops.items():
            if text and text.lower() in IDLE_LOC_OPS:
                out.append((lx, lz, loc_id, op))
                break
    return out


def spawn_bot(server, name, x, z, level=0, radius=8, worn_slots=None,
              stat_level=70, inv_slots=None):
    idx = BOT_INDEX_BASE + len(_BOTS)
    b = Player(username=name, player_index=idx, cur_x=x, cur_z=z,
               cur_level=level, spawn_x=x, spawn_z=z, spawn_level=level,
               running=True)
    b.writer = _NULL
    b.packet_writer = _NULL
    # Same CollisionFlagMap real sessions get at login
    # (game_server.py: session._collision_ref = map_loader.collision;
    # NpcWorld holds the same object). Without it a bot falls into the
    # boot-edge branch of _in_op_range, _in_ap_range and _walk_to_loc
    # (§60), which skips ReachStrategy AND the line-of-sight raycast —
    # bots melee through walls and shoot through them.
    b._collision_ref = server.map_loader.collision
    b.wander_radius = radius
    b.idle = 0
    b.greeted = set()               # usernames already said hi to

    pis = PlayerInfoState(idx, name, registry=server.player_registry)
    pis._cur_x, pis._cur_z = x, z
    pis._running = True
    b.player_info_state = pis

    _init_combat(server, b, stat_level)
    equip_bot(server, b, worn_slots or [None] * 12)
    # Backpack copy — same pattern as the worn copy above. Tools live
    # here (_best_tool scans inv 93 + worn), so a bot carries whatever
    # the caller carries: axes, pickaxes, food, all detected by the
    # existing code with no bot-specific item logic.
    inv = get_inv(b, INV_INVENTORY)
    for i, slot in enumerate(inv_slots or []):
        if i < len(inv):
            inv[i] = slot
    _charge_everything(server, b)
    b.loc_targets = _scan_locs(server, x, z, level, radius)

    server.player_registry.register(idx, pis)
    _BOTS.append(b)
    logger.info(f"bot '{name}' at ({x},{z},{level}) index={idx} "
                f"cb={pis.combat_level} locs={len(b.loc_targets)}")
    return b


# ---------------------------------------------------------------------------
# Behaviour
# ---------------------------------------------------------------------------

def _nearest_player(b, server, dist=PLAYER_NOTICE_RANGE):
    best = None
    for s in server._players.values():
        if not (s.logged_in and s.fully_ready) or s.cur_level != b.cur_level:
            continue
        d = max(abs(s.cur_x - b.cur_x), abs(s.cur_z - b.cur_z))
        if d <= dist and (best is None or d < best[0]):
            best = (d, s)
    return best[1] if best else None


def _busy(b):
    """True when the bot is doing something. target_x alone is NOT enough:
    a bot in melee is adjacent, so _clear_target has already set it to -1
    while the fight is still going. engaged_npcs covers being attacked
    without having chosen an interaction (retaliation, aggro)."""
    if b.interaction is not None or b.target_x >= 0:
        return True
    st = getattr(b, "combat", None)
    return bool(st is not None and st.engaged_npcs)


def _try_fight(b, server, bus):
    npcs = server.npc_world.npcs_in_range(
        b.cur_x, b.cur_z, b.cur_level, NPC_SEARCH_RANGE)
    random.shuffle(npcs)
    for npc in npcs:
        # start_npc_attack returns False when the npc has no Attack op or
        # no registered handler, so no need to pre-filter.
        if not npc.dead and start_npc_attack(b, npc, bus):
            return True
    return False


def _try_loc(b, server):
    if not b.loc_targets:
        return False
    lx, lz, loc_id, op = random.choice(b.loc_targets)
    server.interactions._handle_locobj(
        b, "loc", op,
        {"id": loc_id, "x": lx, "z": lz, "subop": 0, "ctrl": False, "op": op})
    return True


def _wander(b):
    r = b.wander_radius
    b.target_x = b.spawn_x + random.randint(-r, r)
    b.target_z = b.spawn_z + random.randint(-r, r)
    b.running = random.random() < 0.6
    b.player_info_state.set_move_speed(2 if b.running else 1)


def _pick_activity(b, server, bus):
    for choice in random.sample(("fight", "loc", "wander"), 3):
        if choice == "fight" and _try_fight(b, server, bus):
            return
        if choice == "loc" and _try_loc(b, server):
            return
        if choice == "wander":
            _wander(b)
            return


def _flavour(b, server):
    """Greetings and the odd emote. No facing: OSRS derives a player's
    angle from their movement bitcodes and from interaction face-locks,
    and nothing turns you toward a nearby player. Bots get the same
    facing a real player gets, from set_walk/set_run in
    process_movement."""
    pis = b.player_info_state
    busy = _busy(b)
    near = _nearest_player(b, server)

    if near is not None and near.username not in b.greeted \
            and random.random() < GREET_CHANCE:
        b.greeted.add(near.username)
        pis.set_chat(random.choice(GREETINGS))
        return
    if _EMOTE_SEQS and not busy and random.random() < EMOTE_CHANCE:
        pis.set_sequence(random.choice(_EMOTE_SEQS))
    if random.random() < CHAT_CHANCE:
        pis.set_chat(random.choice(CHATTER))


def _tick_bot(b, server, bus, tick):
    # PlayerInputProcess.process() mirror — previousCoords snapshot
    # BEFORE game logic moves the bot. Bots skip GameCycle's input
    # phase (not in _players), and the unified static op gate
    # (_late_step: fire only when NOT moved this tick) reads it.
    b.prev_x, b.prev_z = b.cur_x, b.cur_z

    pis = b.player_info_state
    # Last tick's one-shots: every observer has encoded them by now.
    # ponytail: this also zeroes needs_appearance, which would drop a
    # mid-life gear change. Unreachable today — gear is spawn-time only,
    # and prepare_tick still builds the first appearance because
    # _cached_appearance is None.
    pis.clear_pending()

    if b.idle > 0:
        b.idle -= 1
    elif not _busy(b):
        _pick_activity(b, server, bus)
        b.idle = random.randint(IDLE_MIN, IDLE_MAX)

    # PlayerMainProcess ordering below, and the order is load-bearing.
    # run_npc_combat owns apply_pending_hits (player->NPC damage landing,
    # i.e. the hitsplats), process_retaliates (the NPC engaging back),
    # process_aggression and npc_combat_tick (NPC swings). combat.py:485
    # moved them out of process_tick precisely so they run BEFORE
    # process_interaction — running them after decrements a delay-1 hit
    # on the tick it was queued and produces 0-tick hits.
    server.combat_system.run_npc_combat(b, tick)

    # Range checks, re-routing onto a moving NPC, handler dispatch, then
    # movement. Falls back to plain movement when interaction is None.
    process_interaction(b, server.map_loader, bus, tick)

    server.combat_system.process_tick(b, tick)   # regen, poison, dying

    _flavour(b, server)

    pis._cur_x, pis._cur_z = b.cur_x, b.cur_z
    server.player_registry.update_position(
        b.player_index, b.cur_level, b.cur_x, b.cur_z)
    pis.prepare_tick()


class BotScript(PluginScript):
    def startup(self, bus, server):
        global _EMOTE_SEQS
        self.server = server
        self.bus = bus
        self._last_tick = -1
        seqs = _load_seq_ids(server.dumps_loader)
        _EMOTE_SEQS = [seqs[n] for n in EMOTE_NAMES if n in seqs]
        bus.subscribe_unbound("player_tick", self._on_tick)
        logger.info(f"BotScript ready ({len(_EMOTE_SEQS)} emotes)")

    def _on_tick(self, session=None, tick=None, **kw):
        if tick == self._last_tick:
            return                       # one drive per tick, not per observer
        self._last_tick = tick
        for b in _BOTS:
            try:
                _tick_bot(b, self.server, self.bus, tick)
            except Exception as e:
                logger.error(f"bot '{b.username}' tick: {e}", exc_info=True)


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

@command("bot", usage="::bot [name] [radius] [level]",
         help="Spawn a fake player carrying a copy of your gear "
              "(worn + inventory).")
def cmd_bot(session, server, args):
    name = args[0] if args else f"Bot{len(_BOTS) + 1}"
    radius = int(args[1]) if len(args) > 1 else 8
    level = int(args[2]) if len(args) > 2 else 70
    if len(_BOTS) >= 50:
        raise CommandError("bot limit reached (50)")
    worn_slots = [session.worn[wp] for wp in range(12)]
    inv_slots = list(get_inv(session, INV_INVENTORY))
    b = spawn_bot(server, name, session.cur_x, session.cur_z,
                  session.cur_level, radius, worn_slots, level, inv_slots)
    _msg(session, f"Spawned '{name}' (cb {b.player_info_state.combat_level}, "
                  f"{len(b.loc_targets)} locs in range).")


@command("botclear", help="Remove all bots.")
def cmd_botclear(session, server, args):
    for b in _BOTS:
        server.player_registry.unregister(b.player_index)
    n = len(_BOTS)
    _BOTS.clear()
    _msg(session, f"Removed {n} bot(s).")
"""
commands.py - the ::console command system.

A registry-based command dispatcher for CLIENT_CHEAT (opcode 34).
game_server._handle_client_cheat hands the raw command line to
dispatch(); everything else lives here so new commands are one
@command-decorated function away.

    @command("tele", usage="<x> <z>", help="Teleport to a tile")
    def cmd_tele(session, server, args): ...

Handler contract: fn(session, server, args) where args is the
whitespace-split argument list (the command word removed). Raise
CommandError("message") for user-facing errors; anything else is
caught, logged, and reported generically.

What works fully (verified against rsprot/rsmod wire formats):
  teleporting (via engine.game.movement.telejump - GPI teleport block
  + the tick loop's automatic REBUILD_NORMAL), NPC spawning
  (NpcWorld._spawn is picked up by NPC_INFO's per-tick range scan),
  inventory item spawning (UPDATE_INV_FULL inv 93, rsmod's
  -(1234+invId) combinedId convention), ground items
  (OBJ_ADD_SPECIFIC), stats (UPDATE_STAT_V2), anims/gfx/overhead
  chat (PLAYER_INFO SEQUENCE / PLAYER_SPOTANIM_SPECIFIC / CHAT),
  varps/varbits by id OR name, run energy/weight, music, arbitrary
  interface opens, arbitrary RUNCLIENTSCRIPTs, IF_SETEVENTS.

Known limits (infrastructure, not command-level):
  - plane/level teleports: the map/rebuild pipeline is level-0 only,
    so ::tele takes x z without a level argument.
  - spawned items are display-state only (no interaction handlers);
    spawned NPCs don't persist across restarts.
"""

import logging
import shlex
from pathlib import Path

logger = logging.getLogger("rsprox.commands")

COMMANDS = {}      # name -> _Cmd
_ALIASES = {}      # alias -> name


class CommandError(Exception):
    """User-facing command failure - message is sent to the chatbox."""


class _Cmd:
    def __init__(self, fn, name, usage, help_text, aliases):
        self.fn = fn
        self.name = name
        self.usage = usage
        self.help = help_text
        self.aliases = aliases


def command(name, usage="", help="", aliases=()):
    def deco(fn):
        cmd = _Cmd(fn, name, usage, help, tuple(aliases))
        COMMANDS[name] = cmd
        for a in aliases:
            _ALIASES[a] = name
        return fn
    return deco


# ---------------------------------------------------------------------------
# Send helpers - canonical bodies live in api/player_output/output.py
# (batch 1, moves #2/#3/#3b). _msg is deliberately RE-EXPORTED here:
# five modules import it from commands (stats, npc_content_loader,
# tournament_supplies, player_poison, content/bot).
# ---------------------------------------------------------------------------

from api.player_output.output import _flush_varps, _msg, _send


def _int(value, what="value"):
    try:
        return int(value)
    except ValueError:
        raise CommandError(f"{what} must be a number, got '{value}'")


# ---------------------------------------------------------------------------
# Name lookup tables - moved to api/parsers/sym_resolve.py (S6)
# ---------------------------------------------------------------------------

from api.parsers.sym_resolve import _display_names, _resolve_id, _sym


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------

def dispatch(session, server, line):
    """Handle a ::command line. Returns True if a command ran (or
    errored with a user message), False if the line was empty."""
    line = line.strip()
    if not line:
        return False
    try:
        parts = shlex.split(line)
    except ValueError:
        parts = line.split()
    word, args = parts[0].lower(), parts[1:]
    cmd = COMMANDS.get(word) or COMMANDS.get(_ALIASES.get(word, ""))
    if cmd is None:
        _msg(session, f"Unknown command: {word} - try ::help")
        return True
    try:
        cmd.fn(session, server, args)
    except CommandError as e:
        _msg(session, str(e))
        if cmd.usage:
            _msg(session, f"Usage: ::{cmd.name} {cmd.usage}")
    except Exception:
        logger.exception(f"[{session.username}] ::{line} failed")
        _msg(session, f"Command '{word}' failed - see server log.")
    return True


# ===========================================================================
# Commands
# ===========================================================================

@command("help", usage="[command]", aliases=("commands",),
         help="List commands, or show one command's usage")
def cmd_help(session, server, args):
    if args:
        cmd = COMMANDS.get(args[0]) or COMMANDS.get(_ALIASES.get(args[0], ""))
        if cmd is None:
            raise CommandError(f"No such command: {args[0]}")
        _msg(session, f"::{cmd.name} {cmd.usage} - {cmd.help}")
        if cmd.aliases:
            _msg(session, f"Aliases: {', '.join(cmd.aliases)}")
        return
    names = ", ".join(sorted(COMMANDS))
    _msg(session, f"Commands: {names}")
    _msg(session, "::help <command> for usage.")


@command("pos", help="Show position, region, zone, build area",
         aliases=("coords", "loc"))
def cmd_pos(session, server, args):
    x, z = session.cur_x, session.cur_z
    region = (x >> 6) << 8 | (z >> 6)
    _msg(session, f"Position: ({x}, {z})  region {region}  "
                  f"zone ({x >> 3}, {z >> 3})")
    _msg(session, f"Build center: ({session.build_center_x}, "
                  f"{session.build_center_z})")


# ---------------------------------------------------------------------------
# Teleporting
# ---------------------------------------------------------------------------

# Well-known destinations (surface, level 0).
TELE_PLACES = {
    "toa": (3356, 9120),
    "lumbridge": (3222, 3218), "lumby": (3222, 3218),
    "varrock": (3212, 3428),
    "falador": (2965, 3378), "fally": (2965, 3378),
    "ge": (3164, 3487), "grandexchange": (3164, 3487),
    "draynor": (3093, 3244),
    "edgeville": (3087, 3496), "edge": (3087, 3496),
    "alkharid": (3293, 3184),
    "camelot": (2757, 3477), "seers": (2725, 3472),
    "ardougne": (2662, 3305), "ardy": (2662, 3305),
    "catherby": (2809, 3435),
    "canifis": (3495, 3485),
    "barbvillage": (3082, 3420),
    "rimmington": (2957, 3214),
    "portsarim": (3012, 3222),
    "yanille": (2606, 3093),
    "tutorial_island": (1686, 6080), "tut": (1686, 6080),
    "the_inferno": (2270, 5344), "inferno": (2270, 5344),
    "prifddinas": (3264, 6064), "prif": (3264, 6064),
    "fort_collosseum": (1823, 3105), "collosseum": (1823, 3105),
    "fight_cave": (2399, 5088), "fight": (2399, 5088),
    "vorkath": (2272, 4049), "vork": (2272, 4049),
    "nex": (2905, 5200),
    "gwd": (2875, 5310), "godwars": (2875, 5310),
}


# teleport() extracted to engine.game.movement.telejump - all callers
# now import from there. Kept as a thin wrapper for cmd_tele/cmd_home.
from engine.game.movement import telejump


@command("exactmove", usage="<dx> <dz> [ticks]",
         help="Test EXACT_MOVE: arc from here to here+delta over N ticks")
def cmd_exactmove(session, server, args):
    if len(args) < 2:
        raise CommandError("Usage: ::exactmove <dx> <dz> [ticks]")
    try:
        dx, dz = int(args[0]), int(args[1])
        ticks = int(args[2]) if len(args) > 2 else 2
    except ValueError:
        raise CommandError("Deltas/ticks must be integers.")
    from engine.game.movement import exact_move
    from engine.game.player_queue import delay
    sx, sz = session.cur_x, session.cur_z
    # Face along the dominant axis of travel.
    if abs(dx) >= abs(dz):
        direction = 1536 if dx > 0 else 512
    else:
        direction = 1024 if dz > 0 else 0
    exact_move(session, sx, sz, sx + dx, sz + dz,
               delay1=0, delay2=ticks * 30, direction=direction)
    delay(session, ticks)
    _msg(session, f"exact_move (+{dx},+{dz}) over {ticks} ticks "
                  f"(delayed {ticks}t - clicks should drop)")


@command("forcewalk", usage="<dx> <dz>",
         help="Test forced-walk route (WALK pace, run untouched)")
def cmd_forcewalk(session, server, args):
    if len(args) < 2:
        raise CommandError("Usage: ::forcewalk <dx> <dz>")
    try:
        dx, dz = int(args[0]), int(args[1])
    except ValueError:
        raise CommandError("Deltas must be integers.")
    from engine.game.movement import force_walk
    force_walk(session, session.cur_x + dx, session.cur_z + dz)
    _msg(session, f"force_walk (+{dx},+{dz})")


@command("bas", usage="<seq_id|off>",
         help="Test BAS walk override (agility balance render)")
def cmd_bas(session, server, args):
    if not args:
        raise CommandError("Usage: ::bas <seq_id|off>")
    st = session.player_info_state
    if args[0] == "off":
        st.set_bas_override(None)
        _msg(session, "BAS override cleared")
        return
    try:
        seq = int(args[0])
    except ValueError:
        raise CommandError("seq_id must be an integer or 'off'.")
    st.set_bas_override({2: seq, 3: seq, 4: seq, 5: seq})
    _msg(session, f"BAS walk slots 2-5 -> seq {seq}")


@command("tele", usage="<x> <z> | <place>",
         help="Teleport to coordinates or a named place (::tele list)",
         aliases=("tp", "to"))
def cmd_tele(session, server, args):
    if not args:
        raise CommandError("Where to?")
    if args[0] == "list":
        _msg(session, "Places: " + ", ".join(sorted(set(TELE_PLACES))))
        return
    if len(args) == 1 and not args[0].lstrip("-").isdigit():
        place = TELE_PLACES.get(args[0].lower())
        if place is None:
            raise CommandError(f"Unknown place '{args[0]}' - ::tele list")
        x, z = place[0], place[1]
        level = place[2] if len(place) >= 3 else 0
    else:
        coords = args[0].replace(",", " ").split() + args[1:]
        if len(coords) < 2:
            raise CommandError("Need both x and z")
        x, z = _int(coords[0], "x"), _int(coords[1], "z")
        level = _int(coords[2], "level") if len(coords) >= 3 else 0
        if not (1024 <= x <= 4096 and 1024 <= z <= 12000):
            raise CommandError(f"({x}, {z}) is outside the world bounds")
        if not (0 <= level <= 3):
            raise CommandError(f"Level must be 0-3, got {level}")
    telejump(session, x, z, level)
    _msg(session, f"Teleported to ({x}, {z}, level={level}).")
    logger.info(f"[{session.username}] ::tele -> ({x},{z},L{level})")


@command("home", help="Teleport to the spawn point")
def cmd_home(session, server, args):
    telejump(session, session.spawn_x, session.spawn_z, session.spawn_level)
    _msg(session, "Teleported home.")


# ---------------------------------------------------------------------------
# Instance region debug (Wave 1)
# ---------------------------------------------------------------------------

@command("inst", usage="[region_id] [src_level]",
         help="Allocate an instance copy of a region and jump in "
              "(default: 9033 KBD lair)")
def cmd_inst(session, server, args):
    mgr = getattr(server, "instance_regions", None)
    if mgr is None:
        raise CommandError("Instance region manager not initialised")
    if getattr(session, "_debug_instance", None) is not None:
        raise CommandError("Already in a debug instance - ::instfree first")

    rid = _int(args[0], "region_id") if args else 9033
    src_level = _int(args[1], "src_level") if len(args) >= 2 else 0

    region = mgr.allocate([rid], src_level=src_level)

    # Landing tile: known-good lever landing for the KBD lair,
    # otherwise the centre of the copied square.
    if rid == 9033:
        ix, iz = region.to_instance(2271, 4680)
    else:
        ix = region.base_x + region.width_tiles // 2
        iz = region.base_z + region.length_tiles // 2

    session._debug_instance = region
    session._inst_return = (session.cur_x, session.cur_z, session.cur_level)
    telejump(session, ix, iz, 0)
    _msg(session, f"Instance uid={region.uid} slot={region.slot} - "
                  f"jumped to ({ix}, {iz}).")
    logger.info(f"[{session.username}] ::inst region={rid} "
                f"uid={region.uid} base=({region.base_x},{region.base_z})")


@command("instfree", help="Leave and free the debug instance")
def cmd_instfree(session, server, args):
    mgr = getattr(server, "instance_regions", None)
    region = getattr(session, "_debug_instance", None)
    if mgr is None or region is None:
        raise CommandError("No debug instance active")

    x, z, level = getattr(session, "_inst_return", None) or \
        (session.spawn_x, session.spawn_z, session.spawn_level)
    telejump(session, x, z, level)
    mgr.free(region)
    session._debug_instance = None
    session._inst_return = None
    _msg(session, f"Instance uid={region.uid} freed.")
    logger.info(f"[{session.username}] ::instfree uid={region.uid}")


@command("instleave", help="Leave and destroy your current instance")
def cmd_instleave(session, server, args):
    mgr = getattr(server, "instance_manager", None)
    if mgr is None:
        raise CommandError("Instance manager not initialised")
    inst_session = mgr.session_for_player(session)
    if inst_session is None:
        raise CommandError("Not inside an instance")
    key = inst_session.key
    x, z, level = mgr.leave(session, inst_session, server.tick)
    from engine.game.movement import telejump
    telejump(session, x, z, level)
    _msg(session, f"Left instance ({key}).")
    logger.info(f"[{session.username}] ::instleave key={key}")


# ---------------------------------------------------------------------------
# Player visuals
# ---------------------------------------------------------------------------

@command("anim", usage="<seq id|name>", aliases=("seq",),
         help="Play a player animation (-1 resets)")
def cmd_anim(session, server, args):
    if not args:
        raise CommandError("Which animation?")
    seq = _resolve_id(server, "seq.sym", args[0], "seq")
    session.player_info_state.set_sequence(seq & 0xFFFF)
    _msg(session, f"Playing seq {seq}.")


@command("gfx", usage="<spotanim id|name> [height]", aliases=("spot",),
         help="Play a spotanim (graphic) on yourself")
def cmd_gfx(session, server, args):
    from api.player_output.output import _send_player_spotanim
    if not args:
        raise CommandError("Which spotanim?")
    gfx = _resolve_id(server, "graphic.sym", args[0], "spotanim")
    height = _int(args[1], "height") if len(args) > 1 else 0
    # Wire verified field-by-field identical to the hand-built
    # PLAYER_SPOTANIM_SPECIFIC block this replaced (s7 audit).
    _send_player_spotanim(session, gfx, height=height)
    _msg(session, f"Playing gfx {gfx}.")


@command("say", usage="<text>", help="Say something overhead")
def cmd_say(session, server, args):
    if not args:
        raise CommandError("Say what?")
    session.player_info_state.set_chat(" ".join(args))


@command("msg", usage="<text>", help="Echo a MESSAGE_GAME line")
def cmd_msg(session, server, args):
    _msg(session, " ".join(args) if args else "(empty)")


# ---------------------------------------------------------------------------
# Vars
# ---------------------------------------------------------------------------

def _resolve_var(server, token):
    """token -> ('varp'|'varbit', id). Numeric = varp id; names resolve
    through DumpsLoader (dump.varp + dump.varbit names)."""
    loader = getattr(server, "dumps_loader", None)
    if token.lstrip("-").isdigit():
        return "varp", int(token)
    if loader is not None:
        vtype, vid = loader.resolve_var(token)
        if vid is not None:
            return vtype, vid
    raise CommandError(f"Unknown var '{token}'")


@command("varp", usage="<id|name> <value>", help="Set a varp and flush")
def cmd_varp(session, server, args):
    if len(args) < 2:
        raise CommandError("Need var and value")
    vtype, vid = _resolve_var(server, args[0])
    value = _int(args[1])
    if vtype == "varbit":
        session.varps.set_varbit(vid, value)
        defn = session.varps.store.get(vid)
        if defn is not None:
            session.varps.dirty.add(defn[0])   # force-send even if unchanged
    else:
        session.varps.set_varp(vid, value)
        session.varps.dirty.add(vid)           # force-send even if unchanged
    _flush_varps(session)
    _msg(session, f"{vtype} {args[0]} ({vid}) = {value}")


@command("varbit", usage="<id|name> <value>", help="Set a varbit and flush")
def cmd_varbit(session, server, args):
    if len(args) < 2:
        raise CommandError("Need varbit and value")
    if args[0].lstrip("-").isdigit():
        vid = int(args[0])
    else:
        vtype, vid = _resolve_var(server, args[0])
        if vtype != "varbit":
            raise CommandError(f"'{args[0]}' is a {vtype}, not a varbit")
    session.varps.set_varbit(vid, _int(args[1]))
    _flush_varps(session)
    _msg(session, f"varbit {args[0]} ({vid}) = {args[1]}")


@command("getvar", usage="<id|name>", help="Read a varp/varbit's value")
def cmd_getvar(session, server, args):
    if not args:
        raise CommandError("Which var?")
    vtype, vid = _resolve_var(server, args[0])
    value = (session.varps.get_varbit(vid) if vtype == "varbit"
             else session.varps.get_varp(vid))
    _msg(session, f"{vtype} {args[0]} ({vid}) = {value}")


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------

# Stats wire canonical home is api/stats/stats.py (S2 split). No
# external users import these through commands any more (s7 grep) -
# the import serves the in-file stat commands only.
from api.stats.stats import STAT_NAMES, _send_stat, xp_for_level


@command("lvl", usage="<skill|id> <level>", aliases=("setlevel", "level"),
         help="Set a skill's level (xp derived from the level)")
def cmd_lvl(session, server, args):
    if len(args) < 2:
        raise CommandError("Need skill and level")
    token = args[0].lower()
    if token.isdigit():
        stat = int(token)
    else:
        hits = [i for i, n in enumerate(STAT_NAMES) if n.startswith(token)]
        if len(hits) != 1:
            raise CommandError(f"Unknown skill '{args[0]}'")
        stat = hits[0]
    if not 0 <= stat < len(STAT_NAMES):
        raise CommandError(f"Skill id 0..{len(STAT_NAMES)-1}")
    level = _int(args[1], "level")
    if not 1 <= level <= 99:
        raise CommandError("Level must be 1..99")
    _send_stat(session, stat, level)
    _msg(session, f"{STAT_NAMES[stat].capitalize()} set to {level}.")


@command("master", help="Set all skills to 99")
def cmd_master(session, server, args):
    for stat in range(len(STAT_NAMES)):
        _send_stat(session, stat, 99)
    _msg(session, "All skills set to 99.")


@command("heal", help="Restore hitpoints and prayer to full")
def cmd_heal(session, server, args):
    stats = getattr(session, "stats", None)
    if stats is None:
        raise CommandError("Stats not initialized")
    level, centi = stats[3]                 # STAT_HITPOINTS
    session.max_hp = level
    session.hp = level
    # current level rides in UPDATE_STAT_V2 - send hp as current
    _send_stat(session, 3, level, centi // 100)
    # Prayer back to the xp-implied base (stats[5][0] is the CURRENT
    # drainable level - same model the prayer drain subtracts from).
    from api.stats.stats import xp_for_level
    pcur, pcenti = stats[5]                 # STAT_PRAYER
    pbase = 1
    while pbase < 99 and pcenti // 100 >= xp_for_level(pbase + 1):
        pbase += 1
    if pcur != pbase:
        stats[5] = [pbase, pcenti]
        _send_stat(session, 5, pbase, pcenti // 100)
    # Restore special attack energy to 100% (varp 300, 1000 = 100%)
    session.varps.set_varp(300, 1000)
    # Cure poison/venom
    from api.mechanics.toxins.player_poison import cure_poison
    cure_poison(session)
    _msg(session, "You feel much better.")


@command("resetstats", help="Set all skills back to 1 (hitpoints 10)")
def cmd_resetstats(session, server, args):
    for stat in range(len(STAT_NAMES)):
        level = 10 if STAT_NAMES[stat] == "hitpoints" else 1
        _send_stat(session, stat, level)
    _msg(session, "Stats reset.")


# ---------------------------------------------------------------------------
# Items - inventory (inv 93) + ground objs
# ---------------------------------------------------------------------------

# Inventory model - moved to engine/game/inv.py; UPDATE_INV_FULL wire
# - moved to api/player_output/output.py (S5).
from engine.game.inv import INV_INVENTORY, _get_inv
from api.player_output.output import _send_inv


# cmd_item removed - ::item now routes to content/item_picker.py
# (the visual item spawner). Direct numeric spawning is no longer
# available; use the picker's Spawn-X op for bulk quantities.


@command("empty", help="Clear the inventory display")
def cmd_empty(session, server, args):
    inv = _get_inv(session)
    inv.clear()
    _send_inv(session, INV_INVENTORY, inv)
    _msg(session, "Inventory cleared.")


@command("obj", usage="<id|name> [count]", aliases=("ground",),
         help="Drop a ground item at your feet")
def cmd_obj(session, server, args):
    if not args:
        raise CommandError("Which item?")
    obj_id = _resolve_id(server, "obj.sym", args[0], "item",
                          dump="dump.obj")
    count = _int(args[1], "count") if len(args) > 1 else 1
    # Registry + OBJ_ADD_SPECIFIC - engine/game/ground_obj owns the
    # wire format now (level 0, public, permanent - as before).
    server.ground_objs.spawn_and_send(
        session, obj_id, count, session.cur_x, session.cur_z,
        tick=server.tick)
    _, by_id = _sym(server, "obj.sym")
    _msg(session, f"Dropped {count}x {by_id.get(obj_id, obj_id)} "
                  f"at ({session.cur_x}, {session.cur_z}).")


@command("delobj", help="Delete all ground items on your tile")
def cmd_delobj(session, server, args):
    reg = server.ground_objs
    objs = reg.find_at(session.cur_x, session.cur_z,
                       getattr(session, "cur_level", 0))
    if not objs:
        raise CommandError("No ground items on this tile")
    for gobj in objs:
        reg.remove_and_send(session, gobj)
    _msg(session, f"Removed {len(objs)} ground item(s).")


# ---------------------------------------------------------------------------
# NPCs
# ---------------------------------------------------------------------------

@command("pnpc", usage="<npc id|-1>", help="Transform your appearance (-1 restores it)")
def cmd_pnpc(session, server, args):
    if len(args) != 1:
        raise CommandError("Usage: ::pnpc <npc id|-1>")
    npc_id = _int(args[0], "NPC id")
    npc = None if npc_id == -1 else server.npc_world.npc_types.get(npc_id)
    if npc is None and npc_id != -1:
        raise CommandError(f"Unknown NPC id {npc_id}")
    session.player_info_state.set_sequence(-1)
    session.player_info_state.set_npc_transformation(npc)


@command("npc", usage="<id|name> [count]", help="Spawn an NPC at your tile")
def cmd_npc(session, server, args):
    if not args:
        raise CommandError("Which NPC?")
    npc_id = _resolve_id(server, "npc.sym", args[0], "npc",
                          dump="dump.npc")
    count = min(_int(args[1], "count") if len(args) > 1 else 1, 10)
    world = getattr(server, "npc_world", None)
    if world is None:
        raise CommandError("NPC world not loaded")
    spawned = 0
    for _ in range(count):
        spawned += world._spawn(npc_id, session.cur_x, session.cur_z, 0)
    _, by_id = _sym(server, "npc.sym")
    _msg(session, f"Spawned {spawned}x {by_id.get(npc_id, npc_id)} "
                  f"(picked up by NPC_INFO next tick).")
    logger.info(f"[{session.username}] ::npc {npc_id} x{spawned}")


@command("god", aliases=("godmode",),
         help="Toggle god mode (1-hit kills + invincibility)")
def cmd_god(session, server, args):
    session.god_mode = not getattr(session, "god_mode", False)
    state = "ON - 1-hit kills, no damage taken" if session.god_mode \
        else "OFF"
    _msg(session, f"God mode: {state}")
    logger.info(f"[{session.username}] god mode {'ON' if session.god_mode else 'OFF'}")


# ---------------------------------------------------------------------------
# Interfaces / CS2 / events - debugging tools
# ---------------------------------------------------------------------------

@command("if", usage="<interface id>", aliases=("openif", "interface"),
         help="Open an interface as a main modal")
def cmd_if(session, server, args):
    from api.player_output.ui_api import _open_sub, _runclientscript, \
        SUB_MODAL, CS2_MAINMODAL_OPEN
    from api.config.refs import components
    if not args:
        raise CommandError("Which interface?")
    iface = _int(args[0], "interface id")
    _runclientscript(session, CS2_MAINMODAL_OPEN, -1, -1)
    _open_sub(session, iface, *components.toplevel_osrs_stretch_mainmodal,
              SUB_MODAL, f"::if {iface}")
    _msg(session, f"Opened interface {iface} in mainmodal.")


@command("overlay", usage="<interface id>",
         help="Open an interface as a floater overlay")
def cmd_overlay(session, server, args):
    from api.player_output.ui_api import _open_sub, SUB_OVERLAY
    from api.config.refs import components
    if not args:
        raise CommandError("Which interface?")
    iface = _int(args[0], "interface id")
    _open_sub(session, iface, *components.toplevel_osrs_stretch_floater,
              SUB_OVERLAY, f"::overlay {iface}")
    _msg(session, f"Opened interface {iface} in floater.")


@command("closeif", help="Close mainmodal, sidemodal and floater",
         aliases=("close",))
def cmd_closeif(session, server, args):
    from api.player_output.ui_api import close_modals, _close_sub
    from api.config.refs import components
    close_modals(session)
    _close_sub(session, *components.toplevel_osrs_stretch_floater,
               "::closeif")
    _msg(session, "Closed modal/overlay slots.")


@command("cs2", usage="<script id> [args...]", aliases=("script",),
         help="Run a clientscript (ints and quoted strings)")
def cmd_cs2(session, server, args):
    from api.player_output.output import _build_runclientscript
    from net.protocol_defs_r243 import ServerProt
    if not args:
        raise CommandError("Which script?")
    script = _int(args[0], "script id")
    cs_args = []
    for a in args[1:]:
        cs_args.append(int(a) if a.lstrip("-").isdigit() else a)
    _send(session, ServerProt.RUNCLIENTSCRIPT,
          _build_runclientscript(script, *cs_args), f"CS2_{script}")
    _msg(session, f"Ran cs2 {script}({', '.join(map(str, cs_args))}).")


@command("events", usage="<iface> <comp> [start end] [mask]",
         help="Send IF_SETEVENTS (mask default Op1=2, ops1-10=2046)")
def cmd_events(session, server, args):
    from api.player_output.interfaces import build_if_set_events_from_mask
    from net.protocol_defs_r243 import ServerProt
    if len(args) < 2:
        raise CommandError("Need interface and component")
    iface, comp = _int(args[0]), _int(args[1])
    start = _int(args[2]) if len(args) > 2 else 0
    end = _int(args[3]) if len(args) > 3 else start
    mask = _int(args[4]) if len(args) > 4 else 2   # IfEvent.Op1
    payload = build_if_set_events_from_mask(iface, comp, start, end, mask)
    _send(session, ServerProt.IF_SETEVENTS_V2, payload,
          f"IF_SETEVENTS({iface}:{comp})")
    _msg(session, f"Events {iface}:{comp} subs {start}..{end} "
                  f"mask {hex(mask)}.")


# ---------------------------------------------------------------------------
# Misc state
# ---------------------------------------------------------------------------

@command("energy", usage="[0-100]", help="Set run energy % (default 100)")
def cmd_energy(session, server, args):
    from net.packet_framing import JagBuf
    from net.protocol_defs_r243 import ServerProt
    pct = _int(args[0], "energy") if args else 100
    pct = max(0, min(100, pct))
    buf = JagBuf(capacity=2)
    buf.p2(pct * 100)             # UPDATE_RUNENERGY: p2(0..10000)
    _send(session, ServerProt.UPDATE_RUNENERGY, buf.to_bytes(),
          "UPDATE_RUNENERGY")
    _msg(session, f"Run energy set to {pct}%.")


@command("weight", usage="<kg>", help="Set displayed carried weight")
def cmd_weight(session, server, args):
    from net.packet_framing import JagBuf
    from net.protocol_defs_r243 import ServerProt
    kg = _int(args[0], "weight") if args else 0
    buf = JagBuf(capacity=2)
    buf.p2(kg & 0xFFFF)           # UPDATE_RUNWEIGHT: p2(kg, signed)
    _send(session, ServerProt.UPDATE_RUNWEIGHT, buf.to_bytes(),
          "UPDATE_RUNWEIGHT")
    _msg(session, f"Weight set to {kg}kg.")


@command("music", usage="<midi id|name>", help="Play a music track")
def cmd_music(session, server, args):
    from api.player_output.output import _build_midi_song_v2
    from net.protocol_defs_r243 import ServerProt
    if not args:
        raise CommandError("Which track?")
    midi = _resolve_id(server, "midi.sym", args[0], "track")
    _send(session, ServerProt.MIDI_SONG_V2, _build_midi_song_v2(midi),
          f"MIDI_SONG({midi})")
    _, by_id = _sym(server, "midi.sym")
    _msg(session, f"Playing {by_id.get(midi, midi)}.")


@command("loc", usage="<id> [shape]",
         help="Place a loc at your tile (shape default=10/wall)")
def cmd_loc(session, server, args):
    if not args:
        raise CommandError("Usage: ::loc <id> [shape]")
    loc_id = _resolve_id(server, "loc.sym", args[0], "loc",
                          dump="dump.loc")
    shape = _int(args[1], "shape") if len(args) > 1 else 10
    from engine.game.loc_world import _send_loc_add_to
    _send_loc_add_to(session, loc_id, session.cur_x, session.cur_z,
                     0, shape, 0)
    _msg(session, f"Placed loc {loc_id} shape={shape} at "
                  f"({session.cur_x},{session.cur_z})")


@command("playsound", usage="<id> [loops] [delay]",
         help="Play a synth sound by ID. e.g. ::playsound 585")
def cmd_playsound(session, server, args):
    if not args:
        raise CommandError("Usage: ::playsound <id> [loops] [delay]")
    from api.player_output.output import _synth_sound
    synth_id = _int(args[0], "synth_id")
    loops = _int(args[1], "loops") if len(args) > 1 else 1
    delay = _int(args[2], "delay") if len(args) > 2 else 0
    _synth_sound(session, synth_id, loops=loops, delay=delay)
    _msg(session, f"SYNTH_SOUND({synth_id}) loops={loops} delay={delay}")


@command("rawsound", usage="<14 hex chars>",
         help="Send a literal seven-byte revision 243 SOUND_AREA payload.")
def cmd_rawsound(session, server, args):
    """Send seven literal revision 243 SOUND_AREA payload bytes.

    Field order is id (p2Alt2), size (p1Alt1), loops (p1Alt1),
    radius (p1Alt3), local coordinate (p1), and delay (p1).
    The server supplies the enclosure header and nested index.
    """
    if not args:
        raise CommandError("Usage: ::rawsound <14 hex chars>")
    from engine.game import loc_world as lw
    from net.protocol_defs_r243 import ServerProt
    hexstr = args[0].replace(" ", "").lower()
    try:
        payload = bytes.fromhex(hexstr)
    except ValueError:
        raise CommandError(f"Not hex: {args[0]}")
    if len(payload) != 7:
        raise CommandError(
            f"SOUND_AREA needs exactly 7 payload bytes, got {len(payload)}.")

    x, z, level = session.cur_x, session.cur_z, session.cur_level
    # Log the raw bytes and adjacent 16-bit values for diagnostic comparison.
    windows = [(payload[i] << 8) | payload[i + 1] for i in range(6)]
    logger.info(f"[{session.username}] ::rawsound {payload.hex()} at "
                f"({x},{z}) level={level} 2-byte windows={windows}")
    _msg(session, f"SOUND_AREA raw={payload.hex()} at ({x},{z})")

    lw._send(session, ServerProt.UPDATE_ZONE_PARTIAL_ENCLOSED,
             lw._build_zone_enclosed_header(session, x, z, level)
             + bytes([lw.ZONE_PROT_SOUND_AREA])
             + payload,
             f"ZONE_ENCLOSED[SOUND_AREA](raw={payload.hex()})")


@command("playareasound", usage="<id> [range]", aliases=("areasound",),
         help="Fire a SOUND_AREA at your own tile. e.g. ::areasound 62")
def cmd_playareasound(session, server, args):
    """Isolation tool for the woodcutting disconnect.

    Sends direct to the caller's session, bypassing ZoneUpdateQueue and
    PlayerZoneUpdateProcessor, so a crash here indicts the packet rather
    than the delivery path. Expect to lose the client - run it with one
    account, not two.

    Test order, and what each outcome means:
      ::playsound 2734       SYNTH_SOUND, same id, same archive.
                             Survives + audible -> group 2734 is in the
                             cache and the audio engine works, so the
                             fault is specific to SOUND_AREA.
                             Survives + silent  -> group 2734 is missing
                             or audio is dead; check_synth_group_v1.py.
      ::areasound 62         SOUND_AREA with door_open, a sound common
                             enough that any used cache has it.
                             Crashes -> the SOUND_AREA path is broken
                             for every id; the tree is incidental.
                             Survives -> the packet is fine and 2734 is
                             the problem.
      ::areasound 2734       Confirms the original crash on demand.
    """
    if not args:
        raise CommandError("Usage: ::playareasound <id> [range]")
    from engine.game import loc_world as lw
    synth_id = _int(args[0], "synth_id")
    range_tiles = _int(args[1], "range") if len(args) > 1 else 10
    drop_off = _int(args[2], "dropoff") if len(args) > 2 else 5
    lw._send_sound_area_to(session, synth_id,
                           session.cur_x, session.cur_z,
                           session.cur_level, range_tiles=range_tiles,
                           drop_off=drop_off)
    _msg(session, f"SOUND_AREA({synth_id}) range={range_tiles} "
                  f"dropoff={drop_off} at "
                  f"({session.cur_x},{session.cur_z})")


@command("repairpouches",
         help="Repair all essence pouches (degrade reset, "
              "contents kept)")
def cmd_repairpouches(session, server, args):
    """Stand-in for the Dark Mage / Apprentice Cordelia repair
    dialogues (deferred with NPC-contact content). Delegates to the
    pouch plugin so the state model has exactly one owner."""
    from content.skills.runecrafting.essence_pouch import repair_pouches
    fixed = repair_pouches(session, server)
    _msg(session, f"Repaired {fixed} pouch(es)." if fixed
                  else "Your pouches are in perfect condition.")


@command("spellbook", usage="<standard|ancients|lunars|arceuus>",
         help="Switch spellbook")
def cmd_spellbook(session, server, args):
    books = {"standard": 0, "ancients": 1, "lunars": 2, "arceuus": 3}
    name = args[0].lower() if args else ""
    val = books.get(name)
    if val is None:
        raise CommandError(f"Unknown book. Use: {', '.join(books)}")
    session.varps.set_varbit(4070, val)
    _flush_varps(session)
    _msg(session, f"Spellbook -> {name}")

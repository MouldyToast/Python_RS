"""
api/skills/gathering_loc.py — Driver A: gather-from-loc.

Covers Woodcutting, Mining, Thieving (stalls) and Farming's harvest step.
Content supplies a table; this supplies the loop.

Port of rsmod content/skills/woodcutting/scripts/Woodcutting.kt
(`attempt` / `cut`), retargeted onto rsprox-py's actual mechanisms.

════════════════════════════════════════════════════════════════════
THE LOOP: InteractionState.keep_alive()
════════════════════════════════════════════════════════════════════
Loc clicks construct an InteractionState (kind="loc") in
interaction_dispatcher._handle_locobj. The interaction processor
fires this handler on the first non-moving tick within ReachStrategy
range, then RE-FIRES it every tick while the handler calls
interaction.keep_alive() — rsmod's continueCombat pattern applied to
skilling. keep_alive leaves `interacted` set, so the processor skips
re-routing and re-fires post-movement next cycle: the chop loop.

Ending the loop = returning WITHOUT keep_alive: the interaction
completes and the processor clears it. Every early-out (level gate,
tool gate, full inv, stale node) ends the loop that way. A fresh
click replaces session.interaction; a walk click, telejump, alch
cast, and death all clear it — no re-arm bookkeeping lives here.

Node validity is checked at the top of _gather (_placed), which is
why no engine change to interaction_processor._validate was needed.
Reach is owned by the processor's _in_op_range (ReachStrategy,
wall-aware) — the old copied adjacency clamp is gone.
════════════════════════════════════════════════════════════════════

Tick shape, 1:1 with rsmod:

    action_delay < tick    -> start a cycle (action_delay = tick + 3),
                              no roll this tick
    action_delay == tick   -> cycle complete, roll for the product
    action_delay > tick    -> mid-cycle, keep alive and wait

    skill_anim_delay <= tick -> replay the tool animation, +4

3 and 4 differ on purpose: the animation loops smoothly across gather
cycles instead of restarting every swing.

OP SLOTS: register op1 only. Trees and rocks carry op3=hidden, which is
a placeholder TEXT — and on_op_loc_generic keys on hash(op_text), so
registering op3 would bind the literal string "hidden", which trees AND
rocks share. rsmod can use onOpLoc3 because it keys on the loc TYPE.
The keep_alive loop makes op3 unnecessary here anyway.
"""

__all__ = ["GatherNode", "GatherTool", "GatheringLocPlugin"]

import logging
from dataclasses import dataclass, field

from api.player_output.output import _play_player_anim, _synth_sound
from api.player_output.ui_api import mes
from api.skills.skill_plugin import SkillPlugin
from api.skills.skill_xp import invisible_level_bonus, stat_advance
from api.skills.success_rate import stat_random
from engine.game.inv import _get_inv, inv_add, inv_send

logger = logging.getLogger("rsprox.skills")

GATHER_CYCLE = 3         # rsmod: actionDelay = mapClock + 3
ANIM_CYCLE = 4           # rsmod: skillAnimDelay = mapClock + 4
PARAM_LEVELREQUIRE = 23  # dump.obj param carrying a tool's level req


@dataclass(frozen=True)
class GatherTool:
    """An axe / pickaxe / etc.

    `level` defaults to None meaning "read obj param_23 at
    registration". Only pass it for the few tools missing the param
    (blessed axe). Verified: param_23 is the level requirement —
    bronze 0->1, steel 6, mithril 21, adamant 31, rune 41, dragon 61,
    crystal 71, matching the live game.
    """
    obj: str
    anim: int
    level: int = None


@dataclass(frozen=True)
class GatherNode:
    """One harvestable loc.

    respawn: fixed tick count, or (low, high) for a random range.

    deplete_chance / despawn_time / deplete_range are MUTUALLY
    EXCLUSIVE and pick the depletion model:
      * deplete_chance  per-success roll, rsmod semantics, which are
                        counter-intuitive: deplete when
                        rng.randint(1, 255) > deplete_chance, so 0 means
                        "always deplete" and higher survives more often.
                        255 therefore means NEVER — the never-depletes
                        idiom (essence rocks): pair it with
                        depleted == loc, which _resolve_nodes validates
                        and keeps out of the inert set.
      * despawn_time    shared accumulated-active-cutting-time timer
                        (see _NodeTimers). Oak and above. This is the
                        model that makes several players on one tree
                        share its lifetime.
      * deplete_range   (min, max) successful gathers before the node
                        depletes (OpenRune deplete mechanic 2 —
                        amethyst's 2-3 ores). The threshold is rolled
                        once per node lifetime and the counter cleared
                        on depletion.
    """
    loc: str
    depleted: str
    level: int
    xp: float
    product: str
    respawn: object
    rates: dict                       # {tool_sym: (low, high)}
    deplete_chance: int = None
    despawn_time: int = None
    deplete_range: tuple = None
    product_count: int = 1
    extra: dict = field(default_factory=dict)


@dataclass(frozen=True)
class _Resolved:
    """A GatherNode with every sym turned into an id. Built once at
    registration; the click path only ever reads this."""
    node: GatherNode
    loc_id: int
    depleted_id: int
    product_id: int
    rates: dict


class _NodeTimers:
    """World-scoped, per-node state for despawn_time nodes.

    rsmod puts this in a Controller placed at the NODE'S COORDINATES —
    not on the player:

        Controller(controllers.woodcutting_tree_duration, tree.coords)

    One timer per node, shared by everyone cutting it, which is what
    makes several players share a tree's lifetime rather than each
    depleting it independently.

    rsprox-py has no Controller entity and inventing one for this would
    be overkill, so it is a plain dict owned by the driver. It is skill
    state, not engine state; loc_world should not grow a woodcutting
    field.

    Port of Woodcutting.kt treeSwingDespawnTick / treeDespawnTick.
    """

    __slots__ = ("_t",)

    def __init__(self):
        self._t = {}   # {(x, z, level, loc_id): [active, last_cut, dur]}

    def swing(self, key, tick, duration):
        """Record a swing this tick. Returns True if the node is spent."""
        e = self._t.get(key)
        if e is None:
            self._t[key] = [0, tick, duration]
            return False
        active, last_cut, dur = e
        if last_cut == tick:
            return active >= dur          # already counted this tick
        # rsmod: +1 if cut last tick, -1 if idle.
        active = active + 1 if last_cut == tick - 1 else active - 1
        if active <= 0:
            del self._t[key]
            return False
        e[0], e[1] = active, tick
        return active >= dur

    def clear(self, key):
        self._t.pop(key, None)


class GatheringLocPlugin(SkillPlugin):
    TABLE_KIND = "loc"
    OP_TEXT = ()            # every verb the table's locs actually use
    OPS = (1,)              # op1 only — see the OP SLOTS note above
    TOOLS = ()
    NODES = ()

    # Messages — subclasses override. {level}, {skill}, {product}
    # interpolate.
    LEVEL_MSG = "You need a {skill} level of {level} to do that."
    TOOL_MSG = ("You need a tool to do that.",)
    FULL_MSG = "Your inventory is too full to hold any more {product}."
    SWING_MSG = "You swing at it."
    SUCCESS_MSG = "You get some {product}."
    DEPLETED_MSG = "There is nothing left to gather here."
    FULL_SOUND = None       # synth id for the inventory-full sound
    SUCCESS_SOUND = None    # synth id played on each successful gather
                            # (OpenRune Mining: ORE_OBTAINED_SOUND 3600;
                            # Woodcutting has none)
    DEPLETE_SOUND = None    # synth id played when the node depletes
                            # (rsmod: soundSynth(synths.tree_fall_sound))

    def __init__(self):
        super().__init__()
        self.timers = _NodeTimers()
        self._depleted_ids = set()
        # deplete_range nodes: {node_key: [gathered, threshold]}.
        # World-scoped like _NodeTimers and for the same reason —
        # per-node state, not engine state. OpenRune stores this in a
        # per-player attr keyed by the same coords; identical for one
        # player, and world scope means several players SHARE a
        # crystal's 2-3 yield instead of each getting a private count.
        self._ore_counts = {}

    # ── registration ────────────────────────────────────────────

    def _resolve_nodes(self, server):
        nodes = {}
        for node in self.NODES:
            loc_id = self.resolve(server, node.loc, "loc")
            if loc_id in nodes:
                raise ValueError(
                    f"{type(self).__name__}: duplicate node loc "
                    f"{node.loc!r} (id {loc_id})")
            depleted_id = self.resolve(server, node.depleted, "loc")
            models = sum(x is not None for x in (
                node.deplete_chance, node.despawn_time,
                node.deplete_range))
            if models > 1:
                raise ValueError(
                    f"{type(self).__name__}: {node.loc!r} sets more "
                    f"than one of deplete_chance / despawn_time / "
                    f"deplete_range — they are mutually exclusive "
                    f"depletion models")
            if depleted_id == loc_id and node.deplete_chance != 255:
                raise ValueError(
                    f"{type(self).__name__}: {node.loc!r} is its own "
                    f"depleted form, which is only valid for nodes "
                    f"that never deplete (deplete_chance=255)")
            nodes[loc_id] = _Resolved(
                node=node,
                loc_id=loc_id,
                depleted_id=depleted_id,
                product_id=self.resolve(server, node.product, "obj"),
                rates={self.resolve(server, k, "obj"): v
                       for k, v in node.rates.items()},
            )
            if depleted_id != loc_id:
                self._depleted_ids.add(depleted_id)
        return nodes

    def _resolve_tools(self, server):
        tools = []
        for tool in self.TOOLS:
            obj_id = self.resolve(server, tool.obj, "obj")
            level = tool.level
            if level is None:
                defn = server.entity_defs.objs.get(obj_id)
                level = defn.param_int(PARAM_LEVELREQUIRE, 0) if defn else 0
            tools.append((obj_id, max(1, level), tool.anim))
        # Best tool = highest level requirement. Sort once, here.
        tools.sort(key=lambda t: -t[1])
        return tools

    def _register_hooks(self, bus, server):
        # The REGISTRY owns bus registration, not the plugin: skill op
        # verbs are shared across skills in rev-239 ("Cut" is redwood
        # AND farming vines) and EventBus.subscribe raises on duplicate
        # keys. bind_verb installs one handler per (op, verb) and routes
        # by type id.
        for op in self.OPS:
            for verb in self.OP_TEXT:
                self.registry.bind_verb(bus, "loc", op, verb, self)
        # Depleted locs are recognised-but-inert. Matters for Mining:
        # rocks1/2/3 keep op1=Mine, so without this they would pour into
        # the unresolved worklist forever.
        self.registry.register_inert("loc", self._depleted_ids, plugin=self)

    # ── routing entry points ────────────────────────────────────

    def dispatch(self, session=None, type_id=None, node=None,
                 dispatcher=None, info=None, interaction=None, **_):
        self._gather(session, dispatcher, info, node, interaction)

    def dispatch_unknown(self, session=None, type_id=None, verb=None,
                         kind=None, **_):
        if self.registry.is_inert(kind, type_id):
            mes(session, self.DEPLETED_MSG)
            return
        self.registry.note_unresolved(kind, type_id, verb)
        mes(session, self.DEPLETED_MSG)

    # ── the loop ────────────────────────────────────────────────

    def _gather(self, session, dispatcher, info, entry, interaction=None):
        node = entry.node
        st = session.combat
        tick = self.server.tick

        # Stale-node guard — the loc at these coords is no longer our
        # node (someone else depleted it out from under us, or the
        # click raced a swap). Return without keep_alive: the
        # interaction completes and the processor clears it.
        shape, _angle = self._placed(
            info["x"], info["z"], session.cur_level, entry)
        if shape is None:
            return

        level = session.stats[self.STAT][0]
        if level < node.level:
            mes(session, self.LEVEL_MSG.format(
                level=node.level, skill=self._skill_name(),
                product=self._product_name(entry)))
            return

        tool = self._best_tool(session, level)
        if tool is None:
            for line in self.TOOL_MSG:
                mes(session, line)
            return

        inv = _get_inv(session)
        if inv.free_space() <= 0:
            mes(session, self.FULL_MSG.format(
                product=self._product_name(entry)))
            if self.FULL_SOUND is not None:
                _synth_sound(session, self.FULL_SOUND)
            return

        # rsmod `attempt`: the first click starts the cycle and plays
        # the "you swing" line without rolling.
        if st.action_delay < tick:
            st.action_delay = tick + GATHER_CYCLE
            # ANIM_CYCLE, not GATHER_CYCLE. Seeding both to the same
            # value makes the anim re-trigger land on the exact tick the
            # roll pays out, so the swing visibly restarts as the log
            # appears. DELIBERATE DIVERGENCE: rsmod
            # Woodcutting.kt:87 seeds +3 here and has the same artifact.
            st.skill_anim_delay = tick + ANIM_CYCLE
            _play_player_anim(session, st, tool[2], prio=0)
            mes(session, self.SWING_MSG)
            if interaction is not None:
                interaction.keep_alive()
            return

        if st.skill_anim_delay <= tick:
            if st.action_delay == tick:
                # Roll tick. Defer rather than skip: restarting the
                # swing on the tick the product lands is the artifact
                # §3.1 fixes for the first cycle, and the two cadences
                # realign every 12 ticks (LCM of 3 and 4).
                st.skill_anim_delay = tick + 1
            else:
                st.skill_anim_delay = tick + ANIM_CYCLE
                _play_player_anim(session, st, tool[2], prio=0)

        gathered = False
        if st.action_delay == tick:
            low, high = entry.rates.get(tool[0], (0, 0))
            gathered = stat_random(
                session, self.STAT, low, high, self.rng,
                invisible_level_bonus(session, self.STAT))
            # Per-tool cycle length — the _cycle_ticks hook. Base
            # returns the fixed GATHER_CYCLE; Mining rolls the
            # dragon/crystal pickaxes' 2-tick cycles here. Only the
            # reseed varies: the first cycle of a fresh interaction
            # (the branch above) stays +GATHER_CYCLE, matching
            # OpenRune's `attempt` (mapClock + 3 fixed) against its
            # `mine` (pickaxeActionDelay per cycle).
            st.action_delay = tick + self._cycle_ticks(tool)

        key = (info["x"], info["z"], session.cur_level, entry.loc_id)
        if node.despawn_time is not None:
            spent = self.timers.swing(key, tick, node.despawn_time)
            deplete = gathered and spent
        elif node.deplete_range is not None:
            # OpenRune Mining.kt shouldDeplete, deplete mechanic 2:
            # the node yields randint(min, max) products, then
            # depletes. Threshold rolled once per node lifetime;
            # cleared alongside the despawn timers below.
            deplete = False
            if gathered:
                e = self._ore_counts.get(key)
                if e is None:
                    e = [0, self.rng.randint(*node.deplete_range)]
                    self._ore_counts[key] = e
                e[0] += 1
                deplete = e[0] >= e[1]
        else:
            # rsmod: random.of(1, 255) > depleteChance
            deplete = gathered and (
                self.rng.randint(1, 255) > (node.deplete_chance or 0))

        if gathered:
            added = inv_add(inv, self.server, entry.product_id,
                            node.product_count)
            if added:
                mes(session, self.SUCCESS_MSG.format(
                    product=self._product_name(entry)))
                if self.SUCCESS_SOUND is not None:
                    # OpenRune Mining.kt: soundSynth(ORE_OBTAINED_SOUND)
                    # after every successful gather. Player-targeted,
                    # same as FULL_SOUND.
                    _synth_sound(session, self.SUCCESS_SOUND)
                stat_advance(session, self.STAT, node.xp)
                from content.pets.pet import try_skilling_pet
                try_skilling_pet(session, self.server,
                                 self.STAT, entry.product_id)
                inv_send(session, inv)

        if deplete:
            self.timers.clear(key)
            self._ore_counts.pop(key, None)
            self._deplete(session, info, entry, node)
            return          # node is gone — the loop ends with it

        if interaction is not None:
            interaction.keep_alive()

    # ── depletion ───────────────────────────────────────────────

    def _deplete(self, session, info, entry, node):
        """Swap the node for its depleted form, world-visible, with a
        timed revert.

        World-visible is correct and is what loc_world already does:
        _changes is keyed by coords, not session, and
        player_zone_update_processor handles late-joiner replay and
        rebuild. Everyone sees the stump, including players who arrive
        afterwards, and it reverts for all of them on the same tick.

        IDEMPOTENT: two players succeeding on the same tick both reach
        here. The first swaps; the second finds the loc is no longer the
        node id and returns. Both keep their product, which is correct.
        """
        x, z = info["x"], info["z"]
        level = session.cur_level
        lworld = self.server.loc_world

        # _placed, not _lookup_loc: the latter falls through to
        # loc_angles (static placement) and answers for a node that has
        # already been swapped, which is exactly the case under test.
        shape, angle = self._placed(x, z, level, entry)
        if shape is None:
            return                      # someone else depleted it first

        ticks = node.respawn
        if isinstance(ticks, (tuple, list)):
            ticks = self.rng.randint(ticks[0], ticks[1])

        # In-place swap: to_* default to the from-side values.
        lworld.swap_loc(x, z, level, entry.loc_id, shape, angle,
                        entry.depleted_id)

        layer = lworld._shape_to_layer(shape)
        key = (x, z, level, layer, entry.depleted_id, angle)

        def _revert(_all_sessions):
            e = lworld._changes.get((x, z, level, layer))
            if (e is None or e.get("deleted")
                    or e.get("id") != entry.depleted_id):
                return                  # changed since — validator no-op
            lworld.swap_loc(x, z, level, entry.depleted_id, shape,
                            angle, entry.loc_id)

        lworld.schedule_revert(key, _revert, ticks=ticks)

        # rsmod Woodcutting.kt:156-157 — resetAnim() then the fall
        # sound, in that order. Without the reset the player keeps
        # swinging at bare ground: the last anim was triggered up to
        # GATHER_CYCLE ticks ago and runs for ANIM_CYCLE.
        st = session.combat
        _play_player_anim(session, st, -1, prio=0)
        # skill_anim_delay outlives the node here (CombatState is
        # per-player, not per-node), so clear it too or the next node
        # clicked inside the window inherits a stale re-trigger tick.
        st.skill_anim_delay = 0
        if self.DEPLETE_SOUND is not None:
            # rsmod parity. Woodcutting.kt:157 is
            # soundSynth(synths.tree_fall_sound) — PLAYER-TARGETED
            # (SYNTH_SOUND, opcode 77), not an area sound. Only the
            # cutter hears the tree fall, which is what the live game
            # does too.
            #
            # SOLVED — see sound_area_enclosed_patch_v1. The payload was
            # byte-for-byte correct all along. "Client error: 32,9,33,7"
            # is the client's unhandled-prot reporter: current opcode
            # 32, previous 9, before that 33, length 7. Opcode 32 is in
            # the rev-239 size table but has NO handler, so it framed
            # cleanly, matched no dispatch branch, and hit the
            # fallthrough that closes the socket. SOUND_AREA now ships
            # inside UPDATE_ZONE_PARTIAL_ENCLOSED and works. Keeping
            # _synth_sound here anyway on rsmod parity grounds.
            _synth_sound(session, self.DEPLETE_SOUND)

    # ── helpers ─────────────────────────────────────────────────

    def _placed(self, x, z, level, entry):
        """(shape, angle) if entry.loc_id is STILL the live loc on this
        tile, else (None, None).

        Thin delegate to LocWorld.live_loc_is (move #19 — the body
        this method donated). Do NOT substitute
        loc_world._lookup_loc: its static fall-through answers for a
        node that has already been swapped, which turned both
        idempotency guards into no-ops once. See the
        cross-referencing docstrings on live_loc_is / _lookup_loc.
        """
        return self.server.loc_world.live_loc_is(
            x, z, level, entry.loc_id)

    def _best_tool(self, session, level):
        """Highest-tier usable tool, worn or carried (rsmod findAxe).
        self._tools is pre-sorted best-first at registration."""
        held = {s[0] for s in _get_inv(session) if s is not None}
        for entry in (getattr(session, "worn", None) or []):
            if entry is not None:
                held.add(entry[0])
        for obj_id, req, anim in self._tools:
            if obj_id in held and level >= req:
                return (obj_id, req, anim)
        return None

    def _cycle_ticks(self, tool):
        """Ticks per gather cycle for `tool`; reseeds action_delay
        after each roll (see the Edit 6 call site). Default is the
        fixed GATHER_CYCLE. Mining overrides this for the
        dragon/crystal-tier pickaxes' random 2-tick cycles (OpenRune
        pickaxeActionDelay); Woodcutting inherits the default and is
        unaffected."""
        return GATHER_CYCLE

    def _skill_name(self):
        from api.stats.stats import STAT_NAMES
        return STAT_NAMES[self.STAT].capitalize()

    def _product_name(self, entry):
        defn = self.server.entity_defs.objs.get(entry.product_id)
        return defn.name.lower() if defn and defn.name else "items"

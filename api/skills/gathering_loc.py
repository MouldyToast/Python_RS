__all__ = ["GatherNode", "GatherTool", "GatheringLocPlugin"]

import logging
from dataclasses import dataclass, field

from api.parsers.sym_resolve import resolve_sym
from api.player_output.output import _play_player_anim, _synth_sound
from api.player_output.ui_api import mes
from api.skills.skill_plugin import SkillPlugin
from api.skills.skill_xp import invisible_levels, stat_advance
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
            loc_id = resolve_sym("loc", node.loc)
            if loc_id in nodes:
                raise ValueError(
                    f"{type(self).__name__}: duplicate node loc "
                    f"{node.loc!r} (id {loc_id})")
            depleted_id = resolve_sym("loc", node.depleted)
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
                product_id=resolve_sym("obj", node.product),
                rates={resolve_sym("obj", k): v
                       for k, v in node.rates.items()},
            )
            if depleted_id != loc_id:
                self._depleted_ids.add(depleted_id)
        return nodes

    def _resolve_tools(self, server):
        tools = []
        for tool in self.TOOLS:
            obj_id = resolve_sym("obj", tool.obj)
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

        world = self.server.loc_world
        shape, _ = world.live_loc_is(info["x"], info["z"], session.cur_level, entry.loc_id)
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
                invisible_levels.get(session, self.STAT))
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

    def _deplete(self, session, info, entry, node):
        ticks = node.respawn
        if isinstance(ticks, (tuple, list)):
            ticks = self.rng.randint(*ticks)
        if not self.server.loc_world.swap_if_live(
                info["x"], info["z"], session.cur_level, entry.loc_id, entry.depleted_id, duration=ticks):
            return
        _play_player_anim(session, session.combat, -1, prio=0)
        session.combat.skill_anim_delay = 0
        if self.DEPLETE_SOUND is not None:
            _synth_sound(session, self.DEPLETE_SOUND)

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

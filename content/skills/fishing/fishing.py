"""
content/skills/fishing/fishing.py — Fishing.

The NPC operation starts the cast. A weak player queue runs each catch.

SkillRegistry routes kind="npc"
(bind_verb -> on_op_npc_generic -> npc.type_id table lookup), and the
processor passes `interaction` into dispatch, whose `.op` field is the
clicked op slot.

TWO METHODS PER SPOT. A saltfish spot is op1 "Small Net" (shrimps,
anchovies) and op3 "Bait" (sardine, herring) — the same npc id, two
verbs. Rather than key the defs by op slot (which varies: some
saltfish carry "Net" on op1, the eel spots carry "Bait" on op1), the
methods are matched to op slots AT REGISTRATION by reading each npc's
op texts from the decoded cache (npc_world.npc_types[id].ops) and
matching them against each Method's verbs. dispatch then picks the
method by interaction.op — one dict hit, no click-path string work.
A spot whose cache ops match no method, or two methods claiming the
same slot, fails registration loudly.

ROLL ORDER. Each cycle rolls the method's fish separately, HIGHEST
requirement first, first success wins — proven by the wiki's tuna
curve going conditional at exactly 50 (swordfish's level); see the
defs header.

Check the original spot and its live distance only when a catch is due.
"""

__all__ = ["FishingPlugin"]

from dataclasses import dataclass
from functools import partial

from api.parsers.sym_resolve import resolve_sym
from api.player_output.output import _synth_sound
from api.player_output.ui_api import mes
from api.skills.gathering_attempt import gathering_anim
from api.skills.gathering_tools import ResolvedTool, best_tool, resolve_tools
from api.skills.skill_plugin import SkillPlugin
from api.skills.skill_xp import stat_advance
from api.skills.success_rate import stat_random
from api.stats.stats import STAT_AGILITY, STAT_FISHING, STAT_STRENGTH
from engine.game.inv import (_get_inv, inv_add, inv_has, inv_remove,
                             inv_send)
from engine.game.player_queue import weak_queue
from engine.interact.interaction_state import NpcTarget
from engine.routefinder.reach_strategy import footprint_distance
from engine.world import current_world
from content.skills.fishing.fishing_defs import FISH_CYCLE, SPOTS

SYNTH_INV_FULL = 2277
CATCH_QUEUE = "fishing_catch"


@dataclass(frozen=True)
class _RFish:
    """One fish, resolved: syms -> ids, plus its message strings."""
    product_id: int
    name: str
    level: int
    xp: float
    low: int
    high: int
    plural: bool
    str_agi_level: int
    str_agi_xp: float


@dataclass(frozen=True)
class _RMethod:
    """One method, resolved. fish is DESCENDING by level."""
    fish: tuple
    tools: tuple[ResolvedTool, ...]
    bait: tuple             # obj ids, consume-order
    min_level: int          # lowest fish level (the entry gate)
    action: str
    tool_name: str
    attempt: str
    bait_msg: str
    count_scaling: bool
    fast_bait: int | None = None


class _SpotNode:
    """Table node for one npc id: {op_slot: _RMethod}."""
    __slots__ = ("by_op",)

    def __init__(self, by_op):
        self.by_op = by_op


class FishingPlugin(SkillPlugin):
    STAT = STAT_FISHING
    TABLE_KIND = "npc"
    NODES = SPOTS

    LEVEL_MSG = "You need a Fishing level of {level} to {action} these fish."
    STR_AGI_MSG = ("You need an Agility and Strength level of {level} "
                   "to catch these fish.")
    TOOL_MSG = "You need a {tool} to {action} these fish."
    FULL_MSG = "You don't have enough space in your inventory."

    def __init__(self):
        super().__init__()
        self._verb_binds = set()    # {(op, verb_lower)} seen in the table
        self._method_cache = {}     # {id(Method): _RMethod}

    # ── registration ────────────────────────────────────────────

    def _resolve_nodes(self, server):
        npc_types = getattr(server.npc_world, "npc_types", None) or {}
        nodes = {}
        for spot in self.NODES:
            methods = [(m, self._resolve_method(server, m))
                       for m in spot.methods]
            for sym in spot.npcs:
                npc_id = resolve_sym("npc", sym)
                t = npc_types.get(npc_id)
                ops = getattr(t, "ops", None) or {}
                by_op = {}
                for op, text in ops.items():
                    text_l = text.strip().lower()
                    for m, rm in methods:
                        if any(text_l == v.lower() for v in m.verbs):
                            if op in by_op:
                                raise ValueError(
                                    f"fishing: {sym} op{op} {text!r} "
                                    f"matches two methods")
                            by_op[op] = rm
                            self._verb_binds.add((op, text_l))
                if not by_op:
                    raise ValueError(
                        f"fishing: {sym} (npc {npc_id}) has no op "
                        f"matching its methods — cache ops: {ops}")
                nodes[npc_id] = _SpotNode(by_op)
        return nodes

    def _resolve_method(self, server, m):
        rm = self._method_cache.get(id(m))
        if rm is not None:
            return rm

        fish = tuple(sorted(
            (_RFish(resolve_sym("obj", f.product), f.name,
                    f.level, f.xp, f.low, f.high, f.plural,
                    f.str_agi_level, f.str_agi_xp)
             for f in m.fish),
            key=lambda f: -f.level))

        tools = resolve_tools(m.tools, server.entity_defs.objs, by_level=False)
        rm = _RMethod(
            fish=fish, tools=tools,
            bait=tuple(resolve_sym("obj", b) for b in m.bait),
            min_level=min(f.level for f in fish),
            action=m.action, tool_name=m.tool_name, attempt=m.attempt,
            bait_msg=m.bait_msg, count_scaling=m.count_scaling,
            fast_bait=resolve_sym("obj", "diabolic_worms") if "diabolic_worms" in m.bait else None)
        self._method_cache[id(m)] = rm
        return rm

    def _register_hooks(self, bus, server):
        for op, verb in sorted(self._verb_binds):
            self.registry.bind_verb(bus, "npc", op, verb, self)

    # ── routing ─────────────────────────────────────────────────

    def dispatch(self, session=None, type_id=None, node=None,
                 info=None, interaction=None, tick=None, **_):
        method = node.by_op.get(interaction.op) if interaction else None
        if method is None:
            return
        self._fish(session, method, interaction, tick)

    def dispatch_unknown(self, session=None, type_id=None, verb=None,
                         kind=None, **_):
        # A fishing verb on an npc no table covers — minnows,
        # Tempoross, the quest spots (see the defs header's deferred
        # list). Record for ::skillgaps, tell the player something.
        self.registry.note_unresolved(kind, type_id, verb)
        mes(session, "You can't catch anything at this spot.")

    # ── the loop ────────────────────────────────────────────────

    def _fish(self, session, method, interaction, tick):
        if session.interaction is not interaction:
            return
        attempt = self._prepare(session, method, verbose=True)
        if attempt is None:
            return
        tool, bait = attempt
        target = NpcTarget(interaction.pathing_target)
        gathering_anim(session, tick, tool, start=True)
        mes(session, method.attempt)
        if session.interaction is interaction:
            weak_queue(session, CATCH_QUEUE, self._roll_delay(method, bait),
                       partial(self._attempt_catch, target, method))

    def _roll_delay(self, method, bait):
        cycles = FISH_CYCLE
        if bait is not None and bait == method.fast_bait and self.rng.randrange(2) == 0:
            cycles -= 1
        return cycles

    def _attempt_catch(self, target, method, session):
        if not target.is_present(self.server.npc_world, session.cur_level):
            session.player_info_state.set_face_entity(-1)
            return
        npc = target.npc
        if footprint_distance(session.cur_x, session.cur_z, npc.cur_x, npc.cur_z, npc.size, npc.size) > 1:
            session.player_info_state.set_face_entity(-1)
            return
        attempt = self._prepare(session, method, verbose=False)
        if attempt is None:
            return
        tool, bait = attempt
        gathering_anim(session, self.server.tick, tool)
        self._catch(session, method, bait)
        return self._roll_delay(method, bait)

    def _prepare(self, session, method, *, verbose):
        level = session.stats[self.STAT][0]
        if level < method.min_level:
            if verbose:
                mes(session, self.LEVEL_MSG.format(level=method.min_level, action=method.action))
            return

        floor = method.fish[-1]
        if floor.str_agi_level and (session.stats[STAT_AGILITY][0] < floor.str_agi_level
                                    or session.stats[STAT_STRENGTH][0] < floor.str_agi_level):
            if verbose:
                mes(session, self.STR_AGI_MSG.format(level=floor.str_agi_level))
            return

        tool = best_tool(session, level, method.tools)
        if tool is None:
            if verbose:
                mes(session, self.TOOL_MSG.format(tool=method.tool_name, action=method.action))
            return

        inv = _get_inv(session)
        bait = next((item for item in method.bait if inv_has(inv, item)), None)
        if method.bait and bait is None:
            if verbose:
                mes(session, method.bait_msg)
            return

        if inv.free_space() <= 0:
            if verbose:
                mes(session, self.FULL_MSG)
                _synth_sound(session, SYNTH_INV_FULL)
            return
        return tool, bait

    def _catch(self, session, method, bait):
        level = session.stats[self.STAT][0]
        inv = _get_inv(session)
        boost = current_world().invisible_levels.get(session, self.STAT)
        caught = None
        for f in method.fish:       # descending level, first hit wins
            if level < f.level:
                continue
            if f.str_agi_level and (
                    session.stats[STAT_AGILITY][0] < f.str_agi_level
                    or session.stats[STAT_STRENGTH][0] < f.str_agi_level):
                continue
            if stat_random(session, self.STAT, f.low, f.high,
                           self.rng, boost):
                caught = f
                break

        if caught is not None:
            if bait is not None:
                inv_remove(inv, bait, 1)
            count = (1 + level // 5) if method.count_scaling else 1
            added = inv_add(inv, self.server, caught.product_id,
                            count)
            if added:
                article = "some" if (caught.plural or count > 1) \
                    else "a"
                mes(session, f"You catch {article} {caught.name}.")
                # Anglerfish caught with the faster worms give reduced XP.
                fast = bait is not None and bait == method.fast_bait
                stat_advance(session, self.STAT, caught.xp * 0.66 if fast else caught.xp)
                from content.pets.pet import try_skilling_pet
                try_skilling_pet(session, self.server,
                                 self.STAT, caught.product_id)
                if caught.str_agi_xp:
                    stat_advance(session, STAT_AGILITY,
                                 caught.str_agi_xp)
                    stat_advance(session, STAT_STRENGTH,
                                 caught.str_agi_xp)
                inv_send(session, inv)

"""
content/skills/fishing/fishing.py — Fishing.

The entire skill. Auto-discovered by load_plugins("content", ...) — no
wiring anywhere. All the data is in fishing_defs.py; the behaviour is
here, because Fishing is the one NPC-click gathering skill and gets
its own loop rather than a kind-parameterised gathering_loc (that file
is half loc machinery — depletion models, loc swaps, node timers —
that fishing spots, which are permanent NPCs, have no use for). The
loop below is the same keep_alive shape as gathering_loc's _gather,
with the loc-specific branches removed and a 5-tick cycle.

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

SPOTS ARE PERMANENT. Real spots relocate on a timer; these don't
(static, infinite — the training-dummy precedent of framework
correctness over cosmetic completeness). No depletion, no movement:
the only exits from the loop are the player's (walk away, inventory
full, out of bait) and the npc vanishing from the world.
"""

__all__ = ["FishingPlugin"]

from dataclasses import dataclass

from api.parsers.sym_resolve import resolve_sym
from api.player_output.output import _play_player_anim, _synth_sound
from api.player_output.ui_api import mes
from api.skills.skill_plugin import SkillPlugin
from api.skills.skill_xp import invisible_levels, stat_advance
from api.skills.success_rate import stat_random
from api.stats.stats import STAT_AGILITY, STAT_FISHING, STAT_STRENGTH
from engine.game.inv import (_get_inv, inv_add, inv_has, inv_remove,
                             inv_send)
from content.skills.fishing.fishing_defs import FISH_CYCLE, SPOTS

# Anim replay cadence — same as gathering_loc's ANIM_CYCLE. Runs
# deliberately offset from the 5-tick roll cycle (realigns every 20).
ANIM_CYCLE = 4

# pillory_wrong — the same inventory-full synth Woodcutting and Mining
# play, VERIFIED against rsmod .data/symbols/synth.sym. No catch synth:
# neither reference implements fishing, and guessing an id is worse
# than silence (::skillgaps material, like the level-up jingle).
SYNTH_INV_FULL = 2277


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
    tools: tuple            # (obj_id, level, anim) best-first
    bait: tuple             # obj ids, consume-order
    min_level: int          # lowest fish level (the entry gate)
    action: str
    tool_name: str
    attempt: str
    bait_msg: str
    count_scaling: bool


@dataclass
class _FishingAction:
    roll_tick: int
    animation_tick: int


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

        tools = []
        for t in m.tools:
            obj_id = resolve_sym("obj", t.sym)
            # obj param_23 is the cache's level requirement, exactly as
            # the pickaxes/axes read it (crystal harpoon carries 71).
            # The defs' explicit level covers tools the cache leaves
            # bare (dragon/infernal harpoon 61).
            level = t.level
            obj_type = (getattr(server, "obj_types", None) or {}).get(obj_id)
            params = getattr(obj_type, "params", None) or {}
            level = max(level, params.get(23, 1) or 1)
            tools.append((obj_id, level, t.anim))

        rm = _RMethod(
            fish=fish, tools=tuple(tools),
            bait=tuple(resolve_sym("obj", b) for b in m.bait),
            min_level=min(f.level for f in fish),
            action=m.action, tool_name=m.tool_name, attempt=m.attempt,
            bait_msg=m.bait_msg, count_scaling=m.count_scaling)
        self._method_cache[id(m)] = rm
        return rm

    def _register_hooks(self, bus, server):
        for op, verb in sorted(self._verb_binds):
            self.registry.bind_verb(bus, "npc", op, verb, self)

    # ── routing ─────────────────────────────────────────────────

    def dispatch(self, session=None, type_id=None, node=None, npc=None,
                 info=None, interaction=None, tick=None, **_):
        method = node.by_op.get(interaction.op) if interaction else None
        if method is None:
            return
        self._fish(session, npc, method, interaction, tick)

    def dispatch_unknown(self, session=None, type_id=None, verb=None,
                         kind=None, **_):
        # A fishing verb on an npc no table covers — minnows,
        # Tempoross, the quest spots (see the defs header's deferred
        # list). Record for ::skillgaps, tell the player something.
        self.registry.note_unresolved(kind, type_id, verb)
        mes(session, "You can't catch anything at this spot.")

    # ── the loop ────────────────────────────────────────────────

    def _fish(self, session, npc, method, interaction, tick):
        st = session.combat

        # Spot-gone guard — the npc despawned or died out from under
        # the interaction. Return without keep_alive: the interaction
        # completes and the processor clears it.
        if (npc is None
                or self.server.npc_world.get(npc.index) is not npc
                or npc.dead):
            return

        level = session.stats[self.STAT][0]
        if level < method.min_level:
            mes(session, self.LEVEL_MSG.format(
                level=method.min_level, action=method.action))
            return

        # Barbarian gate: the lowest leaping fish also needs Agility
        # and Strength (15/15 for leaping trout).
        floor = min(method.fish, key=lambda f: f.level)
        if floor.str_agi_level:
            if (session.stats[STAT_AGILITY][0] < floor.str_agi_level
                    or session.stats[STAT_STRENGTH][0] < floor.str_agi_level):
                mes(session, self.STR_AGI_MSG.format(
                    level=floor.str_agi_level))
                return

        tool = self._best_tool(session, level, method.tools)
        if tool is None:
            mes(session, self.TOOL_MSG.format(
                tool=method.tool_name, action=method.action))
            return

        inv = _get_inv(session)
        if method.bait and not any(inv_has(inv, b) for b in method.bait):
            mes(session, method.bait_msg)
            return

        if inv.free_space() <= 0:
            mes(session, self.FULL_MSG)
            _synth_sound(session, SYNTH_INV_FULL)
            return

        # First click starts the cycle: attempt message, no roll —
        # the same `attempt` shape as gathering_loc, on a 5-tick
        # cycle (wiki/Mod Ash: all methods roll every 5 ticks).
        action = interaction.action_state
        if action is None:
            interaction.action_state = _FishingAction(
                roll_tick=tick + FISH_CYCLE,
                animation_tick=tick + ANIM_CYCLE,
            )
            _play_player_anim(session, st, tool[2], prio=0)
            mes(session, method.attempt)
            interaction.keep_alive()
            return

        roll_due = tick >= action.roll_tick
        if action.animation_tick <= tick:
            if roll_due:
                # Roll tick — defer the replay one tick rather than
                # restarting the cast on the tick the fish lands
                # (gathering_loc's §3.1 artifact fix; the 4/5 cadences
                # realign every 20 ticks).
                action.animation_tick = tick + 1
            else:
                action.animation_tick = tick + ANIM_CYCLE
                _play_player_anim(session, st, tool[2], prio=0)

        if roll_due:
            action.roll_tick = tick + FISH_CYCLE
            boost = invisible_levels.get(session, self.STAT)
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
                # Bait is consumed per CATCH, not per attempt (live
                # behaviour; the Zenyte reference agrees). First held
                # bait in defs order.
                for b in method.bait:
                    if inv_remove(inv, b, 1):
                        break
                count = (1 + level // 5) if method.count_scaling else 1
                added = inv_add(inv, self.server, caught.product_id,
                                count)
                if added:
                    article = "some" if (caught.plural or count > 1) \
                        else "a"
                    mes(session, f"You catch {article} {caught.name}.")
                    stat_advance(session, self.STAT, caught.xp)
                    from content.pets.pet import try_skilling_pet
                    try_skilling_pet(session, self.server,
                                     self.STAT, caught.product_id)
                    if caught.str_agi_xp:
                        stat_advance(session, STAT_AGILITY,
                                     caught.str_agi_xp)
                        stat_advance(session, STAT_STRENGTH,
                                     caught.str_agi_xp)
                    inv_send(session, inv)

        interaction.keep_alive()

    # ── helpers ─────────────────────────────────────────────────

    def _best_tool(self, session, level, tools):
        """Highest-tier usable tool, worn or carried — the
        gathering_loc _best_tool idiom against a per-method list."""
        inv = _get_inv(session)
        held = {s[0] for s in inv if s is not None}
        for entry in (getattr(session, "worn", None) or []):
            if entry is not None:
                held.add(entry[0])
        for obj_id, req, anim in tools:
            if obj_id in held and level >= req:
                return (obj_id, req, anim)
        return None

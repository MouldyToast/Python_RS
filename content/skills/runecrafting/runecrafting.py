"""
content/skills/runecrafting/runecrafting.py — Runecrafting.  (v3)

The entire skill. Auto-discovered by load_plugins("content", ...) — no
wiring anywhere. All the data is in runecrafting_defs.py; this file is
the behaviour. Unlike Woodcutting/Mining there is no api/skills driver
to lean on: runecrafting is not a repeated-roll gather loop but a
one-shot batch convert ("click altar, all essence becomes runes"), so
the plugin subclasses SkillPlugin directly and owns its own dispatch.

Reference: OpenRune-Server content/skills/runecrafting/ (rsmod has no
runecrafting — same situation as Mining). The craft shape, messages
and FX are RunecraftAction.kt's; the entry/exit/tiara wiring is
AltarEvents.kt / TiaraEvents.kt's, re-targeted onto rev-239's multiloc
ruins (see runecrafting_defs docstring). Fidelity divergences from
OpenRune, all wiki-verified: live XP decimals, astral x2@82, and NO
bonus XP on multiplied runes.

════════════════════════════════════════════════════════════════════
v3 — COEXISTENCE WITH THE TRANSITION DATA
════════════════════════════════════════════════════════════════════
content/generic/locs/transitions.py loads first (generic < skills in
the package walk) and registers loc_op handlers for every loc its
Skretzo-derived data (loc_transitions.json) or discovery-fallback
pairs cover — which INCLUDES some runecrafting portals and possibly
some ruins, per-loc unpredictably (the v2 boot crash: loc_op1 34751,
earthtemple_exit_portal, was in the data while air/mind/water were
not). Both systems teleport to verified coordinates, so ownership is
a non-issue; the ruins-Enter and portal-Use registrations here now
use subscribe_if_absent, following transitions.py's own stated
precedent ("later registrants fill gaps, never fight" — its
discovery-fallback block does exactly this). A deferred loc is
logged at DEBUG.

The ALTARS stay loud: Craft-rune/Bind go through the skill registry
(the verbs are 100% runecrafting-owned in the cache), and the loc_u
keys below raise on duplicates on purpose — those are runecrafting's
locs, and a second claimant is a content bug worth a boot failure.

════════════════════════════════════════════════════════════════════
THE loc_u CONTRACT (the applied OPLOCT dispatcher)
════════════════════════════════════════════════════════════════════
Item-on-loc (OPLOCT) rides the full loc-click body with op="t"; the
bus probe runs, in priority order,

    "loc_u_obj"  keyed by the USED obj id   (plugin owns the item)
    "loc_u"      keyed by the TARGET loc id (plugin owns the loc)
    "loc_u_default"                          ("Nothing interesting
                                              happens." after walking)

Runecrafting owns LOCS (ruins, altars), not items, so everything here
registers through script_dsl's on_op_loc_u — one handler per loc,
which inspects info["obj"] and routes. Contract consequences:

  * The used obj id is CLIENT-SUPPLIED and there is no component
    filter in the dispatcher, so a spell cast on the ruins arrives
    here too. Every handler verifies the obj is one it accepts AND is
    still actually held (inv_has) before acting — rsmod objectVerify,
    done plugin-side.
  * Once a loc id is claimed, the engine default never fires for it —
    an accepted-loc/unaccepted-item combination must speak for
    itself (NOTHING_MSG), or the player gets silence.

Multiloc note: the dispatcher resolves the ruins BASE to the
player's current variant BEFORE the bus probe, so the variant ids are
what actually arrive. All three ids (base + both variants) are
registered anyway — the base key covers any statically-placed variant
and costs nothing.

════════════════════════════════════════════════════════════════════
WHAT STILL NEEDS runecrafting_engine_patch_v2
════════════════════════════════════════════════════════════════════
Only Edit 1, the wearpos_change publish (tiara-worn varbit sync).
Unpatched, the varbits refresh at login only — equip a tiara, relog,
and the ruins show Enter. Everything else works on the current
engine; Edit 3 (the loc_u helpers) is already applied.

════════════════════════════════════════════════════════════════════
THE CRAFT LOOP
════════════════════════════════════════════════════════════════════
Same InteractionState.keep_alive() machinery as gathering_loc, but a
one-shot: first fire plays anim/spotanim/sound and arms
st.action_delay = tick + 3 (OpenRune RUNECRAFT_WAIT_CYCLE); the fire
on that tick consumes every valid essence in one batch, adds
runes * multiplier, awards xp * essence, and returns WITHOUT
keep_alive — one batch per click, matching the live altar. Gates
(level, essence) are checked before arming AND re-checked at the
fire, so essence dropped mid-delay degrades to the no-essence line
instead of a phantom craft.

Rune add can never fail for space: every accepted essence is either
non-stackable (each removal frees a slot) or an existing stack (dark
fragments — removing it frees one), and runes stack, needing at most
one slot.
"""

__all__ = ["RunecraftingPlugin"]

import logging
import math
from dataclasses import dataclass

from api.player_output.output import (_play_player_anim,
                                      _send_player_spotanim,
                                      _synth_sound)
from api.player_output.ui_api import mes
from api.script.script_dsl import (on_op_loc_u, on_player_login,
                                   on_wearpos_change)
from api.skills.skill_plugin import SkillPlugin
from api.skills.skill_xp import stat_advance
from api.stats.stats import STAT_RUNECRAFT
from content.skills.runecrafting.runecrafting_defs import (ALTARS,
                                                           PLAIN_TIARA,
                                                           RC_CAPES)
from engine.game.inv import (_get_inv, inv_add, inv_count, inv_has,
                             inv_remove, inv_send)
from engine.game.movement import telejump

logger = logging.getLogger("rsprox.skills")

# FX. seq/spotanim VERIFIED against rev-239 osrs-dumps symbols
# (seq.sym 791 human_runecraft, spotanim.sym 186 runecrafting); the
# synth is unnamed in the rev-239 sym file and is OpenRune
# RunecraftAction.RUNECRAFT_SOUND — same raw-constant treatment as
# Mining's ore-obtained 3600.
SEQ_RUNECRAFT = 791
SPOT_RUNECRAFT = 186
SPOT_HEIGHT = 100            # OpenRune: spotanim(..., height = 100)
SYNTH_RUNECRAFT = 2710
CRAFT_DELAY = 3              # OpenRune RUNECRAFT_WAIT_CYCLE


@dataclass(frozen=True)
class _Resolved:
    """A RuneAltar with every sym turned into an id. Built once at
    registration; the click path only ever reads this."""
    node: object
    altar_id: int
    product_id: int
    essence_ids: tuple


class RunecraftingPlugin(SkillPlugin):
    STAT = STAT_RUNECRAFT
    TABLE_KIND = "loc"
    NODES = ALTARS

    # TWO verbs, both 100%-owned. Verified against rev-239 dump.loc:
    #     Craft-rune  x15  the 14 table craft altars + Ourania
    #     Bind        x2   archeus_altar_blood / archeus_altar_soul
    # No other loc in the cache carries either text, so unlike
    # Woodcutting's "Cut" there is nothing to share the routing with.
    OP_TEXT = ("Craft-rune", "Bind")
    OPS = (1,)

    # Ourania carries Craft-rune but its random-rune mechanic is
    # deferred (see defs). Inert = recognised, polite no-op, and it
    # never pours into the ::skillgaps worklist.
    INERT = ("rc_zmi_dungeon_cracked_center_altar",)

    LEVEL_MSG = ("You need a Runecrafting level of {level} to craft "
                 "{product}s.")
    NO_ESSENCE_MSG = "You do not have any {essence} to bind."
    BIND_MSG = "You bind the temple's power into {product}s."
    TIARA_MSG = "You bind the power of the talisman into your tiara."
    NOTHING_MSG = "Nothing interesting happens."

    # ── registration ────────────────────────────────────────────

    def _resolve_nodes(self, server):
        nodes = {}
        for node in self.NODES:
            altar_id = self.resolve(server, node.altar, "loc")
            if altar_id in nodes:
                raise ValueError(
                    f"RunecraftingPlugin: duplicate altar "
                    f"{node.altar!r} (id {altar_id})")
            nodes[altar_id] = _Resolved(
                node=node,
                altar_id=altar_id,
                product_id=self.resolve(server, node.product, "obj"),
                essence_ids=tuple(self.resolve(server, e, "obj")
                                  for e in node.essence),
            )
        return nodes

    def _register_hooks(self, bus, server):
        # The two craft verbs go through the registry (single bus
        # handler per (op, verb), routed by altar id — the standard
        # skill pattern, and the collision check keeps any future
        # skill off these locs).
        for op in self.OPS:
            for verb in self.OP_TEXT:
                self.registry.bind_verb(bus, "loc", op, verb, self)

        plain_tiara_id = self.resolve(server, PLAIN_TIARA, "obj")
        self._cape_ids = tuple(self.resolve(server, c, "obj")
                               for c in RC_CAPES)
        self._tiara_entries = []    # [(tiara_id, varbit_id)]

        for entry in self._nodes.values():
            node = entry.node

            # Ruins Enter / portal Use: specific loc ids ("Enter" is
            # on 797 locs, "Use" on 252 — never bind_verb), deferred
            # to any earlier claimant via _op1_if_absent (see the v3
            # docstring section: the transition data covers some of
            # these locs, per-loc unpredictably).
            if node.ruins_enter is not None:
                self._op1_if_absent(bus, server, node.ruins_enter,
                                    self._make_enter(node))
            if node.exit_portal is not None:
                self._op1_if_absent(bus, server, node.exit_portal,
                                    self._make_exit(node))

            # Talisman / tiara-in-hand used on the ruins: one
            # loc-keyed "loc_u" handler per ruins id, routing by the
            # used obj (the dispatcher's contract — see module
            # docstring). These stay LOUD on duplicates: loc_u keys
            # are runecrafting's alone.
            accepted = set()
            if node.talisman is not None:
                accepted.add(self.resolve(server, node.talisman, "obj"))
            if node.tiara is not None:
                tiara_id = self.resolve(server, node.tiara, "obj")
                accepted.add(tiara_id)
                self._tiara_entries.append((tiara_id, node.varbit))
            if node.ruins and accepted:
                use = self._make_ruins_use(node, frozenset(accepted))
                for r in node.ruins:
                    on_op_loc_u(bus, self.resolve(server, r, "loc"),
                                use)

            # Plain tiara used ON the altar (talisman in inventory)
            # -> the enchanted tiara. DIVERGENCE from OpenRune: its
            # TiaraEvents also allows talisman-on-tiara held anywhere;
            # the live game binds at the altar, so only that path is
            # wired here.
            if node.tiara is not None and node.talisman is not None:
                on_op_loc_u(bus, entry.altar_id,
                            self._make_altar_use(server, node,
                                                 plain_tiara_id))

        # Tiara-worn varbit sync. The varbit is what flips the ruins
        # multiloc to its Enter-op variant, client AND server side
        # (see defs). Login is flushed by player_login_process right
        # after the publish; wearpos_change is flushed by
        # after_equipment_change the same way once patch v2 Edit 1
        # lands.
        on_player_login(bus, self._sync_tiara_varbits)
        on_wearpos_change(bus, self._sync_tiara_varbits)

    def _op1_if_absent(self, bus, server, loc_sym, handler):
        """Register op1 on a ruins/portal loc UNLESS someone earlier
        already owns it. The earlier owner in practice is
        transitions.py's Skretzo data or discovery pairs, whose
        captured destinations are as trustworthy as ours — deferring
        loses nothing, and transitions.py's own fallback block sets
        the precedent (later registrants fill gaps, never fight).
        This replaces the v2 boot crash: loc_op1 34751
        (earthtemple_exit_portal) was in the transition data while
        the air/mind/water portals were not."""
        loc_id = self.resolve(server, loc_sym, "loc")
        if not bus.subscribe_if_absent("loc_op1", loc_id, handler):
            logger.debug(f"RunecraftingPlugin: loc_op1 {loc_sym} "
                         f"({loc_id}) already owned (transition "
                         f"data) — deferring")

    # ── routing entry points ────────────────────────────────────

    def dispatch(self, session=None, type_id=None, node=None,
                 dispatcher=None, info=None, interaction=None, **_):
        self._craft(session, node, interaction)

    def dispatch_unknown(self, session=None, type_id=None, verb=None,
                         kind=None, **_):
        if self.registry.is_inert(kind, type_id):
            mes(session, self.NOTHING_MSG)      # Ourania — deferred
            return
        self.registry.note_unresolved(kind, type_id, verb)
        mes(session, self.NOTHING_MSG)

    # ── the craft ───────────────────────────────────────────────

    def _craft(self, session, entry, interaction=None):
        node = entry.node
        st = session.combat
        tick = self.server.tick
        level = session.stats[self.STAT][0]     # base level: gates
                                                # AND multiplier, per
                                                # OpenRune's
                                                # baseRunecraftingLvl

        if st.action_delay < tick:
            # Fresh click: gate, then arm the 3-tick cycle with the
            # FX. No consumption yet.
            if level < node.level:
                mes(session, self.LEVEL_MSG.format(
                    level=node.level, product=node.name))
                return
            if self._count_essence(session, entry) <= 0:
                mes(session, self.NO_ESSENCE_MSG.format(
                    essence=self._essence_name(entry)))
                return
            _play_player_anim(session, st, SEQ_RUNECRAFT, prio=0)
            _send_player_spotanim(session, SPOT_RUNECRAFT,
                                  height=SPOT_HEIGHT)
            _synth_sound(session, SYNTH_RUNECRAFT)
            st.action_delay = tick + CRAFT_DELAY
            if interaction is not None:
                interaction.keep_alive()
            return

        if st.action_delay > tick:
            # Mid-cycle — hold.
            if interaction is not None:
                interaction.keep_alive()
            return

        # action_delay == tick: the batch fires. Recount — the arm
        # tick's numbers are stale if essence was dropped meanwhile.
        inv = _get_inv(session)
        removed = 0
        for ess_id in entry.essence_ids:
            n = inv_count(inv, ess_id)
            if n > 0:
                removed += inv_remove(inv, ess_id, n)
        if removed <= 0:
            mes(session, self.NO_ESSENCE_MSG.format(
                essence=self._essence_name(entry)))
            return

        mult = 1
        if node.mult_div is not None:
            mult = int(math.floor(level / node.mult_div)) + 1
        inv_add(inv, self.server, entry.product_id, removed * mult)
        inv_send(session, inv)
        # XP per ESSENCE, never per rune — wiki: bonus multiples give
        # no extra experience (OpenRune divergence #3).
        stat_advance(session, self.STAT, removed * node.xp)
        mes(session, self.BIND_MSG.format(product=node.name))
        # No keep_alive: one batch per click, loop ends here.

    # ── ruins entry / portal exit / tiara binding ───────────────

    def _make_enter(self, node):
        """op1 Enter on the varbit==1 ruins variant. No item check
        needed: the dispatcher only resolved the ruins to this
        variant because the tiara varbit was 1, and only
        _sync_tiara_varbits sets that (tiara worn or RC cape)."""
        x, z = node.entrance

        def _enter(session=None, **_):
            telejump(session, x, z, 0)
        return _enter

    def _make_exit(self, node):
        x, z = node.exit

        def _exit(session=None, **_):
            telejump(session, x, z, 0)
        return _exit

    def _make_ruins_use(self, node, accepted_ids):
        """loc_u on the ruins: the used obj must be this altar's
        talisman or tiara AND still held (the id is client-supplied —
        rsmod objectVerify, plugin-side per the dispatcher contract).
        Anything else on a claimed loc must speak for itself: the
        engine default no longer fires for this key."""
        x, z = node.entrance

        def _use(session=None, info=None, **_):
            obj_id = (info or {}).get("obj")
            if obj_id in accepted_ids and inv_has(
                    _get_inv(session), obj_id):
                telejump(session, x, z, 0)
                return
            mes(session, self.NOTHING_MSG)
        return _use

    def _make_altar_use(self, server, node, plain_tiara_id):
        tal_id = self.resolve(server, node.talisman, "obj")
        out_id = self.resolve(server, node.tiara, "obj")
        tiara_xp = node.tiara_xp

        def _use(session=None, info=None, **_):
            obj_id = (info or {}).get("obj")
            inv = _get_inv(session)
            if obj_id != plain_tiara_id \
                    or not inv_has(inv, plain_tiara_id):
                mes(session, self.NOTHING_MSG)
                return
            if not inv_has(inv, tal_id):
                mes(session, "You need a talisman to bind a tiara "
                             "here.")
                return
            inv_remove(inv, plain_tiara_id, 1)
            inv_remove(inv, tal_id, 1)
            inv_add(inv, self.server, out_id, 1)
            inv_send(session, inv)
            stat_advance(session, self.STAT, tiara_xp)
            mes(session, self.TIARA_MSG)
        return _use

    # ── tiara varbits ───────────────────────────────────────────

    def _sync_tiara_varbits(self, session=None, **_):
        """rc_no_tally_required_*: 1 while the matching tiara (or an
        RC cape) is worn, else 0. Compare-before-set so an unrelated
        equipment change doesn't dirty twelve varbits. Callers
        (login process / after_equipment_change) own the flush."""
        worn = getattr(session, "worn", None) or []
        worn_ids = {w[0] for w in worn if w is not None}
        cape = any(c in worn_ids for c in self._cape_ids)
        varps = session.varps
        for tiara_id, varbit_id in self._tiara_entries:
            want = 1 if (cape or tiara_id in worn_ids) else 0
            if varps.get_varbit(varbit_id) != want:
                varps.set_varbit(varbit_id, want)

    # ── helpers ─────────────────────────────────────────────────

    def _count_essence(self, session, entry):
        inv = _get_inv(session)
        return sum(inv_count(inv, e) for e in entry.essence_ids)

    def _essence_name(self, entry):
        defn = self.server.entity_defs.objs.get(entry.essence_ids[0])
        return (defn.name.lower() if defn and defn.name
                else "essence")
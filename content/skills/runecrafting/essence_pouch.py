"""
content/skills/runecrafting/essence_pouch.py — Essence pouches.  (v2)

Fill / Check / Empty on the five pouch tiers, with live degradation
mechanics. Standalone PluginScript, auto-discovered alongside the
runecrafting plugin; neither imports the other (the craft loop never
touches pouches — the live game doesn't auto-draw from them at
altars, the player empties and re-crafts).

Reference: OpenRune-Server content/skills/runecrafting/essencepouch/
(EssencePouch.kt + EssencePouchScript.kt) for the capacity bands,
degrade thresholds and the 0-3 random degrade multiplier — the
colossal table corroborated by the cache itself (its max meaningful
threshold, 8*40+701 = 1021, exactly fills the 10-bit degradation
varbit). The OP DISPATCH is ported from the decompiled CLIENT — see
the next section.

════════════════════════════════════════════════════════════════════
v2 — THE CLIENT SWAPS FILL/EMPTY; DISPATCH MUST MIRROR IT
════════════════════════════════════════════════════════════════════
The client rewrites the pouch inventory options per click via
[proc,inventory_op_override] (script 1786): when [proc,script3197]
answers true, op1="Fill" / op3="Empty" (the cache defaults);
otherwise they SWAP — op1="Empty" / op3="Fill". The wire packet
carries only the op NUMBER, so a server that maps op1→fill
statically (v1 here) runs the wrong action the moment the swap
happens: displayed "Empty" said "You cannot add any more essence".
v1's changelog even dismissed OpenRune's op1 fill-or-empty toggle as
a divergence — OpenRune was modelling exactly this, and the v1 note
was wrong.

script3197(count, capacity, type), transcribed verbatim into
_fill_shown():

    count == capacity            -> false   (op1 = Empty)
    count == 0                   -> true    (op1 = Fill)
    stored-type essence in inv   -> true    (partial + can top up)
    otherwise                    -> false

so:  op1 click -> fill if _fill_shown else empty
     op3 click -> empty if _fill_shown else fill
     op2       -> Check, always.

The equality against capacity is kept EXACT (not >=): after decay a
pouch can hold more than its shrunken capacity, the client then
shows Fill again, and the fill path answers "You cannot add any more
essence to the pouch." — text and action stay aligned because both
sides run the same predicate. The client's capacity operand is
degrade-aware (per-tier procs like script3670), matching _capacity's
bands here.

script3197's type switch also CONFIRMS the type-field enum:
1=rune, 2=pure, 3=daeyalt, 4=guardian — ESSENCE_ENUM below is now
client-verified, not internal. And dark essence fragments appear
NOWHERE in it: they are stackable and pouches never hold them.
v1 accepting them (copied from OpenRune's fillableEssences) was an
error; removed.

════════════════════════════════════════════════════════════════════
STATE LIVES IN REAL rev-239 VARPS/VARBITS — PERSISTENCE IS FREE
════════════════════════════════════════════════════════════════════
All ids VERIFIED against osrs-dumps symbols/config:

    counts   varbit 603/604/605/606 (small..giant, in
             abyssal_pouches1) + 13682 (colossal)
    types    varbit 2088/2089/2090/2091 (3-bit fields in
             abyssal_pouches2) + 13684 (colossal)
    degrade  varp 488/489/490 (rcu_pouch_degradation_med/large/
             giant) + varbit 13683 (colossal, 10 bits)

The character save stores the full varp map, so pouch contents and
wear survive logout with no persistence hook. These varbits are also
what drive the client's option swap above — the swap appearing
in-game is live proof the server writes are landing.

════════════════════════════════════════════════════════════════════
MECHANICS (wiki/OpenRune/client)
════════════════════════════════════════════════════════════════════
    Small    lvl 1   cap 3    never degrades
    Medium   lvl 25  cap 6    -> 3 -> dust
    Large    lvl 50  cap 9    -> 7 -> 5 -> 3 -> dust
    Giant    lvl 75  cap 12   -> 9 -> 8 -> 7 -> 6 -> 5 -> 3 -> dust
    Colossal lvl 25  cap by level (25:8, 50:16, 75:27, 85:40),
                     stepped decay after 8*capacity essence stored

One essence type per pouch at a time. Degrade thresholds grow by
deposited * randint(0,3) per fill (colossal: by deposited exactly);
crossing a band swaps the intact obj for its *_degrade variant
("Your pouch has decayed through use."), and band 0 destroys it
("Your ... has disintegrated."). Wearing a Runecrafting cape (or max
cape — RC_CAPES from the defs) suspends degradation entirely.

DIVERGENCES from OpenRune, deliberate:
  * Fill prefers the pouch's stored type when that essence is in the
    inventory, falling back to the first available; OpenRune always
    picks first-available and then errors on the mismatch even when
    matching essence is right there.
  * Dark essence fragments are NOT fillable (client-confirmed,
    above); OpenRune lists them.
  * ::repairpouches (essence_pouch_command_patch_v1) keeps stored
    essence; OpenRune's resetTier deletes it.

DEFERRED: daeyalt/guardian essence (GOTR content — enum slots 3/4
are reserved AND client-confirmed; add the obj syms to FILLABLE when
it lands), the Dark Mage / Cordelia repair dialogues (the command
stands in).
"""

__all__ = ["EssencePouchPlugin", "repair_pouches"]

import logging
import random
from dataclasses import dataclass

from api.player_output.output import _flush_varps
from api.player_output.ui_api import mes
from api.script.script_dsl import on_op_held, on_op_held_u, resolve_sym
from content.skills.runecrafting.runecrafting_defs import (PURE_ESSENCE,
                                                           RC_CAPES,
                                                           RUNE_ESSENCE)
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.inv import (_get_inv, inv_add, inv_count, inv_remove,
                             inv_send)

logger = logging.getLogger("rsprox.skills")

# Fill preference order when the pouch is empty: pure first (the one
# worth carrying), then rune. Daeyalt/guardian join here with GOTR.
FILLABLE = (PURE_ESSENCE, RUNE_ESSENCE)

# 3-bit type-field enum, CLIENT-VERIFIED via [proc,script3197]'s
# switch: 1=rune, 2=pure, 3=daeyalt, 4=guardian. 0 = empty.
ESSENCE_ENUM = {RUNE_ESSENCE: 1, PURE_ESSENCE: 2}


@dataclass(frozen=True)
class PouchTier:
    """One pouch tier. `bands`: ((threshold_below, capacity), ...) in
    ascending threshold order for medium/large/giant — past the last
    band the capacity is 0 (dust). Colossal uses `steps` instead:
    offsets RELATIVE to its first-decay point (8 * base capacity),
    because its base scales with level. degrade_store is
    ("varp", id) | ("varbit", id) | None; store_max clamps threshold
    writes to the storage field's width."""
    name: str
    level: int
    capacity: int                 # colossal: overridden per level
    intact: str
    degraded: str = None
    count_varbit: int = 0
    type_varbit: int = 0
    degrade_store: tuple = None
    store_max: int = 0
    bands: tuple = ()
    steps: tuple = ()


TIERS = (
    PouchTier("small pouch", level=1, capacity=3,
              intact="rcu_pouch_small",
              count_varbit=603, type_varbit=2088),
    PouchTier("medium pouch", level=25, capacity=6,
              intact="rcu_pouch_medium",
              degraded="rcu_pouch_medium_degrade",
              count_varbit=604, type_varbit=2089,
              degrade_store=("varp", 488), store_max=2000,
              bands=((400, 6), (800, 3))),
    PouchTier("large pouch", level=50, capacity=9,
              intact="rcu_pouch_large",
              degraded="rcu_pouch_large_degrade",
              count_varbit=605, type_varbit=2090,
              degrade_store=("varp", 489), store_max=2000,
              bands=((400, 9), (600, 7), (800, 5), (1000, 3))),
    PouchTier("giant pouch", level=75, capacity=12,
              intact="rcu_pouch_giant",
              degraded="rcu_pouch_giant_degrade",
              count_varbit=606, type_varbit=2091,
              degrade_store=("varp", 490), store_max=2000,
              bands=((200, 12), (300, 9), (400, 8), (600, 7),
                     (800, 6), (1000, 5), (1200, 3))),
    PouchTier("colossal pouch", level=25, capacity=40,
              intact="rcu_pouch_colossal",
              degraded="rcu_pouch_colossal_degrade",
              count_varbit=13682, type_varbit=13684,
              degrade_store=("varbit", 13683), store_max=1023,
              steps=((245, 35), (425, 30), (550, 25), (630, 20),
                     (675, 15), (695, 10), (701, 5))),
)

# Colossal base capacity by base Runecrafting level (OpenRune
# colossalCapacity, matches the wiki).
_COLOSSAL_CAPS = ((85, 40), (75, 27), (50, 16), (25, 8))

STAT_RUNECRAFT = 20     # api.stats.stats — kept literal so this file
                        # has no import edge into the skill framework


class EssencePouchPlugin(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        self.server = server
        self.rng = random.Random()
        self._essence_ids = {sym: resolve_sym("obj", sym)
                             for sym in FILLABLE}
        self._enum_by_id = {oid: ESSENCE_ENUM[sym]
                            for sym, oid in self._essence_ids.items()}
        self._id_by_enum = {v: k for k, v in self._enum_by_id.items()}
        self._cape_ids = tuple(resolve_sym("obj", c) for c in RC_CAPES)

        # {pouch_obj_id: (tier, is_degraded)} — both forms of a tier
        # share storage, capacity comes from the degrade threshold
        # rather than which obj is held (the obj swap is cosmetic
        # bookkeeping, exactly as in OpenRune).
        self._by_obj = {}
        for tier in TIERS:
            self._by_obj[resolve_sym("obj", tier.intact)] = (tier, False)
            if tier.degraded is not None:
                self._by_obj[resolve_sym("obj", tier.degraded)] = (
                    tier, True)

        # Cache iops: iop1/iop3 are CONTEXTUAL (the client swap — see
        # the v2 docstring section), iop2=Check. Bus-first in
        # HeldInteractions.interact, so these win over the engine's
        # held-op defaults.
        for pouch_id in self._by_obj:
            on_op_held(bus, 1, pouch_id, self._op_primary)
            on_op_held(bus, 2, pouch_id, self._op_check)
            on_op_held(bus, 3, pouch_id, self._op_secondary)
            # Essence used on the pouch = Fill, always. One
            # orientation per pair suffices — _handle_held_u tries
            # both orders.
            for ess_id in self._essence_ids.values():
                on_op_held_u(bus, ess_id, pouch_id, self._held_u_fill)

        logger.info(f"EssencePouchPlugin: {len(self._by_obj)} pouch "
                    f"obj(s), {len(self._essence_ids)} essence "
                    f"type(s)")

    # ── held-op entry points ────────────────────────────────────
    # The wire carries op NUMBERS while the client swaps the TEXTS,
    # so both slots dispatch through the same predicate the client
    # uses to decide the swap ([proc,script3197] -> _fill_shown).

    def _op_primary(self, session=None, slot=None, obj_id=None, **_):
        """op1: 'Fill' while _fill_shown, 'Empty' after the swap."""
        tier, _deg = self._by_obj[obj_id]
        if self._fill_shown(session, tier):
            self._fill(session, slot, obj_id)
        else:
            self._empty(session, tier)

    def _op_secondary(self, session=None, slot=None, obj_id=None, **_):
        """op3: the other text — 'Empty' while _fill_shown, 'Fill'
        after the swap."""
        tier, _deg = self._by_obj[obj_id]
        if self._fill_shown(session, tier):
            self._empty(session, tier)
        else:
            self._fill(session, slot, obj_id)

    def _op_check(self, session=None, slot=None, obj_id=None, **_):
        tier, _deg = self._by_obj[obj_id]
        stored = self._stored(session, tier)
        if stored <= 0:
            mes(session, "There are no essences in this pouch.")
            return
        name = self._essence_name(self._stored_type_id(session, tier))
        if stored == 1:
            mes(session, f"There is 1 {name} in this pouch.")
        else:
            mes(session, f"There are {stored} {name}s in this pouch.")

    def _held_u_fill(self, session=None, first_obj=None,
                     first_slot=None, second_obj=None,
                     second_slot=None, **_):
        if first_obj in self._by_obj:
            self._fill(session, first_slot, first_obj)
        elif second_obj in self._by_obj:
            self._fill(session, second_slot, second_obj)

    def _fill_shown(self, session, tier):
        """[proc,script3197](count, capacity, type), verbatim: does
        the client currently label op1 'Fill'? Equality against
        capacity stays EXACT — see the v2 docstring section for the
        overfull-after-decay corner this preserves."""
        stored = self._stored(session, tier)
        level = session.stats[STAT_RUNECRAFT][0]
        if stored == self._capacity(session, tier, level):
            return False
        if stored == 0:
            return True
        stored_id = self._stored_type_id(session, tier)
        return (stored_id is not None
                and inv_count(_get_inv(session), stored_id) > 0)

    # ── fill + degradation ──────────────────────────────────────

    def _fill(self, session, slot, obj_id):
        tier, _deg = self._by_obj[obj_id]
        inv = _get_inv(session)
        # objectVerify — the click's slot must still hold this pouch.
        if slot is None or not (0 <= slot < len(inv)) \
                or inv[slot] is None or inv[slot][0] != obj_id:
            return

        level = session.stats[STAT_RUNECRAFT][0]
        if level < tier.level:
            mes(session, f"This pouch requires level {tier.level} "
                         f"Runecrafting to use.")
            return

        # Essence choice: the pouch's stored type when that essence
        # is in the inventory, else the first fillable present.
        stored = self._stored(session, tier)
        stored_id = self._stored_type_id(session, tier)
        ess_id = None
        if stored > 0 and stored_id is not None \
                and inv_count(inv, stored_id) > 0:
            ess_id = stored_id
        else:
            for candidate in (self._essence_ids[s] for s in FILLABLE):
                if inv_count(inv, candidate) > 0:
                    ess_id = candidate
                    break
        if ess_id is None:
            mes(session, "You do not have any essence to fill your "
                         "pouch with.")
            return
        if stored > 0 and ess_id != stored_id:
            mes(session, "You can only fill this pouch with one type "
                         "of essence at a time.")
            return

        capacity_before = self._capacity(session, tier, level)
        free = capacity_before - stored
        if free <= 0:
            mes(session, "You cannot add any more essence to the "
                         "pouch.")
            return

        deposit = min(inv_count(inv, ess_id), free)
        removed = inv_remove(inv, ess_id, deposit)
        if removed <= 0:
            return
        self._set_stored(session, tier, stored + removed)
        self._set_stored_type(session, tier, self._enum_by_id[ess_id])
        inv_send(session, inv)

        # Degradation: threshold grows by deposited * randint(0,3)
        # (OpenRune random.of(0, 3)); colossal by deposited exactly.
        # An RC/max cape suspends wear entirely.
        if tier.degrade_store is not None \
                and not self._cape_worn(session):
            mult = 1 if tier.steps else self.rng.randint(0, 3)
            thr = self._threshold(session, tier) + removed * mult
            self._set_threshold(session, tier, thr)
            capacity_after = self._capacity(session, tier, level)
            if capacity_after < capacity_before:
                self._decay(session, inv, slot, tier, capacity_after)
                if capacity_after <= 0:
                    _flush_varps(session)
                    return

        mes(session, f"You fill the pouch with {removed} "
                     f"{self._essence_name(ess_id)}.")
        _flush_varps(session)

    def _decay(self, session, inv, slot, tier, capacity_after):
        """A degrade band was crossed this fill. Contents stay put
        even above the shrunken capacity (matching live — decay
        never deletes stored essence); only intake is limited."""
        if capacity_after <= 0:
            mes(session, f"Your {tier.name} has disintegrated.")
            self._set_stored(session, tier, 0)
            if 0 <= slot < len(inv) and inv[slot] is not None \
                    and inv[slot][0] in self._by_obj:
                inv[slot] = None
                inv_send(session, inv)
            return
        mes(session, "Your pouch has decayed through use.")
        if tier.degraded is None:
            return
        intact_id = resolve_sym("obj", tier.intact)
        if 0 <= slot < len(inv) and inv[slot] is not None \
                and inv[slot][0] == intact_id:
            inv[slot] = (resolve_sym("obj", tier.degraded), 1)
            inv_send(session, inv)

    # ── empty ───────────────────────────────────────────────────

    def _empty(self, session, tier):
        stored = self._stored(session, tier)
        if stored <= 0:
            mes(session, "There are no essences in this pouch.")
            return
        ess_id = self._stored_type_id(session, tier)
        if ess_id is None:      # count without a type — corrupted
            self._set_stored(session, tier, 0)      # save; self-heal
            _flush_varps(session)
            return
        inv = _get_inv(session)
        take = min(inv.free_space(), stored)
        if take <= 0:
            mes(session, "You do not have any free space in your "
                         "inventory.")
            return
        added = inv_add(inv, self.server, ess_id, take)
        if added <= 0:
            mes(session, "You do not have any free space in your "
                         "inventory.")
            return
        self._set_stored(session, tier, stored - added)
        inv_send(session, inv)
        _flush_varps(session)

    # ── capacity model ──────────────────────────────────────────

    def _capacity(self, session, tier, level):
        base = tier.capacity
        if tier.steps:                                  # colossal
            base = 0
            for lvl, cap in _COLOSSAL_CAPS:
                if level >= lvl:
                    base = cap
                    break
        if tier.degrade_store is None or self._cape_worn(session):
            return base
        thr = self._threshold(session, tier)
        if tier.steps:
            first_decay = 8 * base
            if thr < first_decay:
                return base
            for delta, cap in tier.steps:
                if thr < first_decay + delta:
                    return min(base, cap)
            return 0
        for limit, cap in tier.bands:
            if thr < limit:
                return cap
        return 0

    def _cape_worn(self, session):
        worn = getattr(session, "worn", None) or []
        return any(w is not None and w[0] in self._cape_ids
                   for w in worn)

    # ── varp/varbit state accessors ─────────────────────────────

    def _stored(self, session, tier):
        return session.varps.get_varbit(tier.count_varbit)

    def _set_stored(self, session, tier, value):
        session.varps.set_varbit(tier.count_varbit, max(0, value))
        if value <= 0:
            self._set_stored_type(session, tier, 0)

    def _stored_type_id(self, session, tier):
        return self._id_by_enum.get(
            session.varps.get_varbit(tier.type_varbit))

    def _set_stored_type(self, session, tier, enum_value):
        session.varps.set_varbit(tier.type_varbit, enum_value)

    def _threshold(self, session, tier):
        kind, var_id = tier.degrade_store
        if kind == "varp":
            return session.varps.get_varp(var_id)
        return session.varps.get_varbit(var_id)

    def _set_threshold(self, session, tier, value):
        kind, var_id = tier.degrade_store
        value = min(value, tier.store_max)      # 10-bit colossal
        if kind == "varp":
            session.varps.set_varp(var_id, value)
        else:
            session.varps.set_varbit(var_id, value)

    # ── helpers ─────────────────────────────────────────────────

    def _essence_name(self, ess_id):
        defn = self.server.entity_defs.objs.get(ess_id)
        return (defn.name.lower() if defn and defn.name
                else "essence")


# ── sandbox repair (wired to ::repairpouches by
#    essence_pouch_command_patch_v1) ─────────────────────────────

def repair_pouches(session, server):
    """Reset every degrade threshold and swap *_degrade objs back to
    intact, inventory-wide. Stands in for the Dark Mage / Cordelia
    dialogues (deferred). DIVERGENCE from OpenRune resetTier:
    stored essence is KEPT — a repair that deletes your essence is a
    trap, not a mechanic. Returns the number of pouches touched."""
    inv = _get_inv(session)
    fixed = 0
    for tier in TIERS:
        if tier.degrade_store is None:
            continue
        kind, var_id = tier.degrade_store
        had_wear = (session.varps.get_varp(var_id) if kind == "varp"
                    else session.varps.get_varbit(var_id)) > 0
        if kind == "varp":
            session.varps.set_varp(var_id, 0)
        else:
            session.varps.set_varbit(var_id, 0)
        degraded_id = (resolve_sym("obj", tier.degraded)
                       if tier.degraded else None)
        swapped = False
        if degraded_id is not None:
            intact_id = resolve_sym("obj", tier.intact)
            for i, s in enumerate(inv):
                if s is not None and s[0] == degraded_id:
                    inv[i] = (intact_id, 1)
                    swapped = True
        if had_wear or swapped:
            fixed += 1
    if fixed:
        inv_send(session, inv)
    _flush_varps(session)
    return fixed
"""
content/tumekens_charging.py — Tumeken's shadow charge management
(Phase 5h of magic port).

Mirrors OpenRune content/other/special-weapons/.../charge/
TumekensShadowCharging.kt: held/worn op handlers + use-rune-on-staff
(held-u) routes into a count-dialog-driven charge flow, plus check and
uncharge. 1 charge = 5 chaos runes + 2 soul runes; MAX 20,000.

Grounded ids: tumekens_shadow=27275, tumekens_shadow_uncharged=27277,
soulrune=566, chaosrune=562 (osrs-dumps obj.sym). Op layout from
dump.obj: uncharged iop2=Wield iop3=Charge; charged iop2=Wield
iop3=Check iop4=Charge iop5=Uncharge — matching OpenRune's
onOpHeld2/3/4/5 registrations exactly.

Adaptation notes:
  - countDialog: ported for real via ui_api.count_dialog
    (RUNCLIENTSCRIPT 108 meslayer_mode7 + RESUME_P_COUNTDIALOG
    continuation). No coroutines, so the resume runs a callback that
    REVALIDATES the whole charge state (slot obj, rune totals, current
    charges) — OpenRune holds protected access across the suspension
    instead; revalidation is the sync-world equivalent.
  - choice2 uncharge confirmation: rsprox has no chat-dialogue engine
    yet — uncharging proceeds without the Proceed/Cancel menu
    (documented deviation; the space check still gates it).
  - objbox(obj, zoom, text) -> mes(text): no obj-dialog interface yet.
  - onOpHeld2(uncharged) blocks Wield with the no-charges message —
    works because held-op bus dispatch runs BEFORE the legacy equip
    default (dual-path pattern).
  - onOpWorn2 -> worn_op2: assumes the worn "Check" op arrives as raw
    worn op 2 (op1=Remove convention); flagged for live verification.
  - Charge state itself is the obj_charges service's session-keyed
    varobj stand-in (see obj_charges.py module doc).
"""

__all__ = ["TumekensShadowChargingPlugin"]

import logging

from engine.game.inv import INV_INVENTORY, _get_inv
from api.player_output.output import _send_inv
from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_op_held, on_op_held_u, on_op_worn
from api.player_output.ui_api import count_dialog, mes

logger = logging.getLogger("rsprox.magic")

TUMEKENS_SHADOW = 27275
TUMEKENS_SHADOW_UNCHARGED = 27277
SOULRUNE = 566
CHAOSRUNE = 562
VAROBJ = "tumeken_charges"

MAX_CHARGES = 20_000
CHAOS_PER_CHARGE = 5
SOUL_PER_CHARGE = 2

_MSG_NO_CHARGES = ("Tumeken's Shadow has no charges! You need to "
                   "charge it with soul runes and chaos runes.")
_MSG_NO_SOUL = ("You don't appear to have any soul runes to charge "
                "Tumeken's shadow with.")
_MSG_NO_CHAOS = ("You don't appear to have any chaos runes to charge "
                 "Tumeken's shadow with.")
_MSG_FULL = "Your Tumeken's shadow is fully charged."
_MSG_NO_SPACE = ("You don't have enough inventory space for the runes "
                 "gained from uncharging Tumeken's Shadow.")


def _inv_total(inv, obj_id):
    return sum(c for o, c in filter(None, inv) if o == obj_id)


def _inv_del(inv, obj_id, count):
    """Strict aggregate delete across stacks (invDel). Caller verifies
    totals first; returns False (mutating nothing) when short."""
    if _inv_total(inv, obj_id) < count:
        return False
    remaining = count
    for i, slot in enumerate(inv):
        if remaining == 0:
            break
        if slot is None or slot[0] != obj_id:
            continue
        take = min(slot[1], remaining)
        inv[i] = (obj_id, slot[1] - take) if slot[1] > take else None
        remaining -= take
    return True


def _inv_add_stackable(inv, obj_id, count):
    """Merge into an existing stack or take the first free slot
    (invAddOrDrop with pre-checked space; runes are stackable)."""
    for i, slot in enumerate(inv):
        if slot is not None and slot[0] == obj_id:
            inv[i] = (obj_id, slot[1] + count)
            return True
    for i, slot in enumerate(inv):
        if slot is None:
            inv[i] = (obj_id, count)
            return True
    return False


class TumekensShadowChargingPlugin(PluginScript):
    def __init__(self):
        self.charges = None

    def startup(self, bus, server):
        charges = getattr(server, "obj_charges", None)
        if charges is None:
            logger.warning("tumekens_charging: obj_charges service "
                           "unavailable — skipping")
            return
        self.charges = charges

        on_op_held(bus, 2, TUMEKENS_SHADOW_UNCHARGED, self._wield_uncharged)
        on_op_held(bus, 3, TUMEKENS_SHADOW_UNCHARGED, self._op_charge)
        on_op_held(bus, 4, TUMEKENS_SHADOW, self._op_charge)
        on_op_held(bus, 5, TUMEKENS_SHADOW, self._op_uncharge)
        on_op_held(bus, 3, TUMEKENS_SHADOW, self._op_check_held)
        on_op_worn(bus, 2, TUMEKENS_SHADOW, self._op_check_worn)

        for staff in (TUMEKENS_SHADOW, TUMEKENS_SHADOW_UNCHARGED):
            for rune in (SOULRUNE, CHAOSRUNE):
                on_op_held_u(bus, staff, rune, self._op_charge_u)

        logger.info("tumekens_charging: held/worn/held-u ops registered")

    # ── op entries ───────────────────────────────────────────────────

    def _wield_uncharged(self, session, **_):
        mes(session, _MSG_NO_CHARGES)

    def _op_charge(self, session, slot=-1, **_):
        self._charge(session, slot)

    def _op_charge_u(self, session, first_slot=-1, **_):
        # onOpHeldU(staff, rune): first = the staff.
        self._charge(session, first_slot)

    def _op_check_held(self, session, slot=-1, **_):
        inv = _get_inv(session)
        obj = inv[slot] if 0 <= slot < len(inv) else None
        self._check_charges(session, obj)

    def _op_check_worn(self, session, **_):
        from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
        self._check_charges(session, session.worn[WEARPOS_RIGHTHAND])

    # ── charge (TumekensShadowCharging.charge) ───────────────────────

    def _charge(self, session, slot):
        inv = _get_inv(session)
        if not (0 <= slot < len(inv)) or inv[slot] is None:
            return
        if _inv_total(inv, SOULRUNE) == 0:
            mes(session, _MSG_NO_SOUL)
            return
        if _inv_total(inv, CHAOSRUNE) == 0:
            mes(session, _MSG_NO_CHAOS)
            return

        # Official behavior: the count dialog shows as long as the
        # player has at least one of each rune, even if the total is
        # not enough to apply a single charge.
        curr = self.charges.get_charges(session, inv[slot], VAROBJ)
        if curr >= MAX_CHARGES:
            mes(session, _MSG_FULL)
            return

        max_apply = min(MAX_CHARGES - curr, self._max_rune_charges(inv))
        question = (f"How many charges do you want to apply? "
                    f"(Up to {max_apply})")
        obj_id = inv[slot][0]

        def on_count(count, _slot=slot, _obj=obj_id):
            self._apply_charges(session, _slot, _obj, count)

        count_dialog(session, question, on_count)

    def _apply_charges(self, session, slot, expect_obj, count):
        """Count-dialog resume — full revalidation (see module doc)."""
        inv = _get_inv(session)
        cur_obj = inv[slot] if 0 <= slot < len(inv) else None
        if cur_obj is None or cur_obj[0] != expect_obj:
            return
        curr = self.charges.get_charges(session, cur_obj, VAROBJ)
        max_apply = min(MAX_CHARGES - curr, self._max_rune_charges(inv))
        requested = min(count, max_apply)
        if requested <= 0:
            return

        # invDel(chaos, soul) — strict, all-or-nothing.
        if _inv_total(inv, CHAOSRUNE) < requested * CHAOS_PER_CHARGE:
            return
        if _inv_total(inv, SOULRUNE) < requested * SOUL_PER_CHARGE:
            return
        _inv_del(inv, CHAOSRUNE, requested * CHAOS_PER_CHARGE)
        _inv_del(inv, SOULRUNE, requested * SOUL_PER_CHARGE)

        result = self.charges.add_charges(session, inv, slot, requested,
                                          VAROBJ, MAX_CHARGES)
        _send_inv(session, INV_INVENTORY, inv)
        from api.obj_charges.obj_charges import Charge
        if isinstance(result, Charge.Failure):
            return
        # Official message: uses "charges" even for a single charge.
        mes(session, f"You apply {requested} charges to your "
                     f"Tumeken's shadow.")

    @staticmethod
    def _max_rune_charges(inv):
        chaos = _inv_total(inv, CHAOSRUNE) // CHAOS_PER_CHARGE
        soul = _inv_total(inv, SOULRUNE) // SOUL_PER_CHARGE
        return min(chaos, soul)

    # ── check (TumekensShadowCharging.checkCharges) ───────────────────

    def _check_charges(self, session, obj):
        n = self.charges.get_charges(session, obj, VAROBJ)
        mes(session, f"Tumeken's shadow has {n} charges remaining.")

    # ── uncharge (TumekensShadowCharging.uncharge) ─────────────────────

    def _op_uncharge(self, session, slot=-1, **_):
        inv = _get_inv(session)
        if not (0 <= slot < len(inv)) or inv[slot] is None:
            return
        curr = self.charges.get_charges(session, inv[slot], VAROBJ)
        if curr == 0:
            self.charges.remove_all_charges(session, inv, slot, VAROBJ)
            return

        space_req = 2
        if _inv_total(inv, SOULRUNE) > 0:
            space_req -= 1
        if _inv_total(inv, CHAOSRUNE) > 0:
            space_req -= 1
        free = sum(1 for s in inv if s is None)
        if free < space_req:
            mes(session, _MSG_NO_SPACE)
            return

        # choice2 confirmation skipped — no dialogue engine (see doc).
        removed = self.charges.remove_all_charges(session, inv, slot,
                                                  VAROBJ)
        if removed <= 0:
            return
        soul = removed * SOUL_PER_CHARGE
        chaos = removed * CHAOS_PER_CHARGE
        _inv_add_stackable(inv, SOULRUNE, soul)
        _inv_add_stackable(inv, CHAOSRUNE, chaos)
        _send_inv(session, INV_INVENTORY, inv)
        mes(session, f"You uncharge your Tumeken's shadow, regaining "
                     f"{soul:,} soul runes and {chaos:,} chaos runes "
                     f"in the process.")

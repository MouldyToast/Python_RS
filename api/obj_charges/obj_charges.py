"""
obj_charges.py — per-obj charge storage (Phase 5g/5h of magic port).

Mirrors OpenRune api/obj-charges/ObjChargeManager.kt and
api/combat/combat-manager/CombatChargeManager.kt: getCharges /
addCharges / reduceWornCharges / removeAllCharges +
attemptDetractWeapon, with the Charge / Uncharge sealed-result shapes.

Varobj stand-in (structural adaptation): OpenRune stores charges in
per-item-instance vars (InvObj.vars, bit-ranged by a varobj def from
varobjbit.toml). rsprox inventories are plain (obj_id, count) tuples
with no instance state, so charges live in `session.obj_charges`
({varobj_name: int}) — ONE charge pool per varobj per session. That is
exact for single-instance items (there is one Tumeken's shadow) and
collapses multiple copies onto one pool; documented limitation until
the inventory grows instance vars. The varobj bit-range still gates
the max representable value (varobjbit.toml `tumeken_charges`
bits 0-14 -> cap 32767), preserving OpenRune's require().

Variant transforms: OpenRune reads `charged_variant` /
`uncharged_variant` obj params (OpenRune custom params 65388/65389,
absent from the vanilla cache), so the pairs are registered here by
content plugins with the same data items.toml supplies
(tumekens_shadow 27275 <-> tumekens_shadow_uncharged 27277).

Worn transforms call combat_equipment_ops.after_equipment_change so
appearance / combat-tab / autocast revalidation all run, mirroring the
engine-side updates OpenRune's worn mutation triggers.
"""

__all__ = ["ObjChargeManager", "CombatChargeManager", "Charge",
           "Uncharge"]

import logging

from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND

logger = logging.getLogger("rsprox.charges")


# ── sealed results (ObjChargeManager.Charge / .Uncharge) ────────────

class Charge:
    class Success:
        pass

    class Failure:
        pass


class _ChargeSuccess(Charge, Charge.Success):
    def __init__(self, added, total):
        self.added = added
        self.total = total


class AddSameObj(_ChargeSuccess):
    pass


class AddChangeObj(_ChargeSuccess):
    def __init__(self, added, total, charged):
        super().__init__(added, total)
        self.charged = charged


class _ChargeFailure(Charge, Charge.Failure):
    def __repr__(self):
        return f"Charge.Failure.{type(self).__name__}"


class ObjNotFound(_ChargeFailure):
    pass


class AlreadyFullCharges(_ChargeFailure):
    pass


Charge.Success.AddSameObj = AddSameObj
Charge.Success.AddChangeObj = AddChangeObj
Charge.Failure.ObjNotFound = ObjNotFound
Charge.Failure.AlreadyFullCharges = AlreadyFullCharges


class Uncharge:
    class Success:
        pass

    class Failure:
        pass


class _UnchargeSuccess(Uncharge, Uncharge.Success):
    def __init__(self, charges_left):
        self.charges_left = charges_left

    @property
    def fully_uncharged(self):
        return self.charges_left == 0

    @property
    def is_failure(self):
        return False


class _UnchargeFailure(Uncharge, Uncharge.Failure):
    fully_uncharged = False

    @property
    def is_failure(self):
        return True

    def __repr__(self):
        return f"Uncharge.Failure.{type(self).__name__}"


class UnchargeObjNotFound(_UnchargeFailure):
    pass


class NotEnoughCharges(_UnchargeFailure):
    pass


Uncharge.Success = _UnchargeSuccess
Uncharge.Failure.ObjNotFound = UnchargeObjNotFound
Uncharge.Failure.NotEnoughCharges = NotEnoughCharges


# ── ObjChargeManager ─────────────────────────────────────────────────

class ObjChargeManager:
    def __init__(self, equip_ctx=None):
        self._varobjs = {}      # {name: bit_cap}
        self._charged = {}      # {uncharged_obj: charged_obj}
        self._uncharged = {}    # {charged_obj: uncharged_obj}
        self._equip_ctx = equip_ctx

    # -- registration (varobjbit.toml / items.toml stand-ins) ------------
    def register_varobj(self, name, start_bit, end_bit):
        self._varobjs[name] = (1 << (end_bit - start_bit + 1)) - 1

    def register_variants(self, charged, uncharged):
        """charged_variant / uncharged_variant param pair."""
        self._charged[uncharged] = charged
        self._uncharged[charged] = uncharged

    def _cap(self, name):
        cap = self._varobjs.get(name)
        if cap is None:
            raise KeyError(f"Unable to find varobj: {name!r}")
        return cap

    # -- store (session varobj stand-in) ----------------------------------
    @staticmethod
    def _store(session):
        store = getattr(session, "obj_charges", None)
        if store is None:
            store = session.obj_charges = {}
        return store

    def get_charges(self, session, obj, name):
        """ObjChargeManager.getCharges — obj None -> 0."""
        self._cap(name)
        if obj is None:
            return 0
        return self._store(session).get(name, 0)

    # -- addCharges (inventory) --------------------------------------------
    def add_charges(self, session, inv, slot, add, name, max_charges):
        cap = self._cap(name)
        if not 0 <= max_charges <= cap:
            raise ValueError(
                f"`max` charges ({max_charges}) must be within range "
                f"[0..{cap}]. (varobj={name!r})")
        obj = inv[slot] if 0 <= slot < len(inv) else None
        if obj is None:
            return Charge.Failure.ObjNotFound()
        curr = self.get_charges(session, obj, name)
        total = min(max_charges, curr + add)
        if curr == total:
            return Charge.Failure.AlreadyFullCharges()
        added = total - curr
        self._store(session)[name] = total

        if curr == 0:
            # OpenRune throws here when the obj is not a registered
            # uncharged variant, to force spawn-permission users to
            # spawn the uncharged form. On rsprox ::item-spawning the
            # CHARGED variant is the normal dev path (no persistence),
            # so an already-charged obj at 0 stored charges skips the
            # transform and just gains charges (AddSameObj). A truly
            # unregistered obj still raises.
            charged = self._charged.get(obj[0])
            if charged is not None:
                inv[slot] = (charged, obj[1])
                self._send_inv(session, inv)
                return Charge.Success.AddChangeObj(added, total, charged)
            if obj[0] not in self._uncharged:
                raise RuntimeError(
                    f"Obj missing `charged_variant` registration: "
                    f"{obj[0]}")

        return Charge.Success.AddSameObj(added, total)

    # -- reduceWornCharges ----------------------------------------------------
    def reduce_worn_charges(self, session, wearpos, name, decrement=1):
        obj = (session.worn[wearpos]
               if wearpos < len(session.worn) else None)
        if obj is None:
            return Uncharge.Failure.ObjNotFound()
        uncharged = self._uncharged.get(obj[0])
        if uncharged is None:
            raise RuntimeError(
                f"Obj missing `uncharged_variant` registration: "
                f"{obj[0]}")
        self._cap(name)

        curr = self.get_charges(session, obj, name)
        if curr < decrement:
            if curr == 0:
                session.worn[wearpos] = (uncharged, obj[1])
                self._after_worn_change(session)
            return Uncharge.Failure.NotEnoughCharges()

        left = curr - decrement
        self._store(session)[name] = left
        if left == 0:
            session.worn[wearpos] = (uncharged, obj[1])
            self._after_worn_change(session)
        return Uncharge.Success(left)

    # -- removeAllCharges (inventory) -------------------------------------------
    def remove_all_charges(self, session, inv, slot, name):
        obj = inv[slot]
        if obj is None:
            raise LookupError(f"No obj in slot {slot}")
        uncharged = self._uncharged.get(obj[0])
        if uncharged is None:
            # Already-uncharged variant: resetting is a no-op transform.
            if obj[0] in self._charged:
                uncharged = obj[0]
            else:
                raise RuntimeError(
                    f"Obj missing `uncharged_variant` registration: "
                    f"{obj[0]}")
        previous = self.get_charges(session, obj, name)
        self._store(session)[name] = 0
        inv[slot] = (uncharged, obj[1])
        self._send_inv(session, inv)
        return previous

    # -- plumbing ----------------------------------------------------------------
    def _after_worn_change(self, session):
        if self._equip_ctx is None:
            return
        from api.inv_plugin.combat_equipment_ops import after_equipment_change
        after_equipment_change(self._equip_ctx, session)

    @staticmethod
    def _send_inv(session, inv):
        from engine.game.inv import INV_INVENTORY
        from api.player_output.output import _send_inv
        _send_inv(session, INV_INVENTORY, inv)


class CombatChargeManager:
    """CombatChargeManager.kt — combat-path charge detraction."""

    def __init__(self, manager):
        self.manager = manager

    def attempt_detract_weapon(self, session, name, decrement=1):
        return self.manager.reduce_worn_charges(
            session, WEARPOS_RIGHTHAND, name, decrement)

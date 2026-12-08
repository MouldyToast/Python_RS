"""Shared charge state and item actions from TSPS CrystalWeapon.js."""

from dataclasses import dataclass

from api.player_output.output import _msg
from api.script.script_dsl import on_op_held, on_op_held_u, on_op_worn
from content.items.crystal_shards import CRYSTAL_SHARD, MAX_CHARGES, prompt_shards, shard_room
from engine.game.inv import _get_inv, inv_send
from engine.game.item import item_meta, item_stack

NEW_CHARGES = 10_000
WARNING_STEP = 500


@dataclass(frozen=True)
class CrystalWeapon:
    name: str
    charged: int
    inactive: int
    charges_key: str
    used_per_percent: int

    def _saved(self, item):
        value = (item_meta(item) or {}).get(self.charges_key)
        return value if isinstance(value, dict) else {}

    def charges_of(self, item):
        charges = self._saved(item).get("charges")
        if type(charges) is int:
            return max(0, min(MAX_CHARGES, charges))
        return NEW_CHARGES if item is not None and item[0] == self.charged else 0

    def used_of(self, item):
        used = self._saved(item).get("used")
        return max(0, used) if type(used) is int else 0

    def _with_state(self, item, obj_id, charges, used):
        meta = dict(item_meta(item) or {})
        meta[self.charges_key] = {"charges": charges, "used": used}
        return item_stack(obj_id, item[1], meta)

    def with_charges(self, item, charges, used):
        return self._with_state(item, self.charged if charges > 0 else self.inactive, charges, used)

    def use_charge(self, session, item):
        left = max(0, self.charges_of(item) - 1)
        if left and left % WARNING_STEP == 0:
            _msg(session, f"<col=ff0000>Your {self.name} has {left} charges remaining.</col>")
        return self._with_state(item, self.charged, left, self.used_of(item) + 1)

    def finish_depletion(self, session, slot, spent, equip_ctx):
        """Apply the inactive item after the charged attack has been queued."""
        if session.worn[slot] is not spent or self.charges_of(spent):
            return False
        session.worn[slot] = self.with_charges(spent, 0, self.used_of(spent))
        if equip_ctx is not None:
            from api.inv_plugin.combat_equipment_ops import after_equipment_change
            after_equipment_change(equip_ctx, session, preserve_special=True)
        return True

    def check(self, session, slot=None, wearpos=None, **_):
        item = session.worn[wearpos] if wearpos is not None else _get_inv(session)[slot]
        if item is None or item[0] != self.charged:
            return
        charges = self.charges_of(item)
        progress = min(100, self.used_of(item) // self.used_per_percent)
        _msg(session, f"Your {self.name} has {charges:,} charges remaining, "
                      f"and {progress}% progress towards corruption.")

    def add_shards(self, session, first_slot, **_):
        item = _get_inv(session)[first_slot]
        if not shard_room(self.charges_of(item)):
            _msg(session, f"Your {self.name} cannot hold any more charges.")
            return

        def apply(inv, slot, charges):
            inv[slot] = self.with_charges(item, charges, self.used_of(item))
            inv_send(session, inv)

        prompt_shards(session, item, self.charges_of, apply)

    def attach(self, bus):
        on_op_held(bus, 3, self.charged, self.check)
        on_op_worn(bus, 2, self.charged, self.check)
        for obj in (self.charged, self.inactive):
            on_op_held_u(bus, obj, CRYSTAL_SHARD, self.add_shards)

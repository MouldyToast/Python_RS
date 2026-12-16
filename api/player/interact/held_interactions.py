"""Held item operations after the overlay has selected a live slot."""
from typing import Protocol

from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.player_output.output import _msg
from engine.events.event_bus import EventBus


class HeldEquipOp(Protocol):
    def __call__(self, player, slot): ...


class HeldDropOp(Protocol):
    def __call__(self, player, slot, *, destroy=False): ...


class HeldInteractions:
    def __init__(self, event_bus: EventBus, equipment: EquipmentDefs,
                 drop_op: HeldDropOp, equip_op: HeldEquipOp):
        self.event_bus = event_bus
        self.equipment = equipment
        self.drop_op = drop_op
        self.equip_op = equip_op

    def examine(self, player, inventory, slot):
        if 0 <= slot < len(inventory) and inventory[slot] is not None:
            _msg(player, self.equipment.examine(inventory[slot][0]))

    def interact(self, player, inventory, slot, op):
        if not 0 <= slot < len(inventory) or inventory[slot] is None:
            return
        obj_id = inventory[slot][0]
        if self.event_bus.publish(f"held_op{op}", obj_id, session=player, slot=slot,
                                  obj_id=obj_id, op=op):
            return
        label = self.equipment.iops(obj_id).get(op, "").strip().lower()
        # Preserve existing item definitions pending wear_op_index resolution.
        if (op == 2 or label in ("wear", "wield", "equip")) and (
                self.equipment.wearpos(obj_id)[0] is not None):
            self.equip_op(player, slot)
        elif label == "drop" or (op == 5 and not label):
            self.drop_op(player, slot)
        elif label in ("destroy", "release"):
            self.drop_op(player, slot, destroy=True)
        else:
            _msg(player, "Nothing interesting happens.")

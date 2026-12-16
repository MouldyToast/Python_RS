"""Dispatch worn item operations for the equipment and bank interfaces."""
from typing import Protocol

from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.player_output.output import _msg
from engine.events.event_bus import EventBus


class WornUnequipOp(Protocol):
    def __call__(self, player, slot): ...


class WornInteractions:
    def __init__(self, event_bus: EventBus, equipment: EquipmentDefs, unequip_op: WornUnequipOp):
        self.event_bus = event_bus
        self.equipment = equipment
        self.unequip_op = unequip_op

    def examine(self, player, worn, slot):
        if 0 <= slot < len(worn) and worn[slot] is not None:
            _msg(player, self.equipment.examine(worn[slot][0]))

    def interact(self, player, worn, slot, op):
        if not 0 <= slot < len(worn) or worn[slot] is None:
            return
        obj_id = worn[slot][0]
        if self.event_bus.publish(f"worn_op{op}", obj_id, session=player, wearpos=slot,
                                  obj_id=obj_id, op=op):
            return
        if op == 1:
            self.unequip_op(player, slot)

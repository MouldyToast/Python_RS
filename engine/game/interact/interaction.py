from dataclasses import dataclass

from engine.game.entity.pathing_entity import PathingEntity
from engine.game.interact.interaction_op import InteractionOp
from engine.game.loc.bound_loc_info import BoundLocInfo


@dataclass(slots=True, eq=False)
class Interaction:
    has_op_trigger: bool
    has_ap_trigger: bool
    ap_range: int
    ap_range_called: bool = False
    interacted: bool = False


class InteractionLoc(Interaction):
    __slots__ = ("target",)

    def __init__(self, target: BoundLocInfo, has_op_trigger: bool, has_ap_trigger: bool,
                 start_ap_range: int):
        super().__init__(has_op_trigger, has_ap_trigger, start_ap_range)
        self.target = target


class InteractionLocOp(InteractionLoc):
    __slots__ = ("op",)

    def __init__(self, op: InteractionOp, target: BoundLocInfo, has_op_trigger: bool,
                 has_ap_trigger: bool, start_ap_range: int = PathingEntity.DEFAULT_AP_RANGE):
        super().__init__(target, has_op_trigger, has_ap_trigger, start_ap_range)
        self.op = op

# OpenRune-Server: engine/interact/src/main/kotlin/org/rsmod/interact/Interactions.kt
from engine.interact.interaction_step import InteractionStep
from engine.interact.interaction_target import InteractionTarget


class Interactions:
    @staticmethod
    def early_step(target: InteractionTarget, has_script_op: bool, valid_op_line: bool,
                   has_script_ap: bool, valid_ap_line: bool) -> InteractionStep:
        return _select(target is InteractionTarget.Pathing and valid_op_line,
                       has_script_op, has_script_ap, valid_ap_line)

    @staticmethod
    def late_step(target: InteractionTarget, has_moved: bool, has_script_op: bool, valid_op_line: bool,
                  has_script_ap: bool, valid_ap_line: bool) -> InteractionStep:
        can_operate = valid_op_line and (target is InteractionTarget.Pathing or not has_moved)
        return _select(can_operate, has_script_op, has_script_ap, valid_ap_line)


def _select(can_operate, has_script_op, has_script_ap, valid_ap_line):
    if can_operate and has_script_op:
        return InteractionStep.TriggerScriptOp
    if valid_ap_line:
        return InteractionStep.TriggerScriptAp if has_script_ap else InteractionStep.TriggerEngineAp
    return InteractionStep.TriggerEngineOp if can_operate else InteractionStep.Continue

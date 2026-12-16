# OpenRune-Server: engine/interact/src/main/kotlin/org/rsmod/interact/InteractionStep.kt
from enum import Enum, auto


class InteractionStep(Enum):
    TriggerScriptAp = auto()
    TriggerScriptOp = auto()
    TriggerEngineAp = auto()
    TriggerEngineOp = auto()
    Continue = auto()

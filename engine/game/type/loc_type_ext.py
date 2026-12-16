# OpenRune-Server: engine/game/src/main/kotlin/org/rsmod/game/type/LocTypeExt.kt
from engine.game.interact.interaction_op import InteractionOp
from or_cache.types.object_server_type import ObjectServerType


def has_op(loc_type: ObjectServerType, op: InteractionOp) -> bool:
    text = loc_type.actions.get(op.slot)
    return bool(text and text.strip() and text.casefold() != "hidden")

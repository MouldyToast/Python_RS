# OpenRune-Server: engine/game/src/main/kotlin/org/rsmod/game/movement/MoveRestrict.kt
from engine.routefinder.collision.collision_strategy import CollisionStrategy
from or_cache.types.move_restrict import MoveRestrict


def collision_strategy(restriction: MoveRestrict) -> CollisionStrategy | None:
    match restriction:
        case MoveRestrict.Normal | MoveRestrict.PassThru:
            return CollisionStrategy.Normal
        case MoveRestrict.Blocked:
            return CollisionStrategy.Blocked
        case MoveRestrict.BlockedNormal:
            return CollisionStrategy.LineOfSight
        case MoveRestrict.Indoors:
            return CollisionStrategy.Indoors
        case MoveRestrict.Outdoors:
            return CollisionStrategy.Outdoors
        case MoveRestrict.NoClip:
            return CollisionStrategy.NoClip
        case MoveRestrict.NoMove:
            return None
    raise ValueError(f"Unknown movement restriction: {restriction}")

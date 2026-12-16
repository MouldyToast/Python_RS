# OpenRune-Server: engine/game/src/main/kotlin/org/rsmod/game/ui/collection/ComponentTargetMap.kt
class ComponentTargetMap(dict[int, int]):
    """Packed component to interface ID, in mount order."""

    def get_component(self, interface: int) -> int | None:
        return next((key for key, group in self.items() if group == interface), None)

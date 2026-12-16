# OpenRune-Server: engine/game/src/main/kotlin/org/rsmod/game/ui/UserInterfaceMap.kt
from engine.game.ui.collection.component_event_map import ComponentEventMap
from engine.game.ui.collection.component_target_map import ComponentTargetMap
from engine.game.ui.collection.component_translation_map import ComponentTranslationMap


class UserInterfaceMap:
    """Transient player state. All attachment points use canonical component IDs."""

    def __init__(self):
        self.top_level = -1
        self.modals = ComponentTargetMap()
        self.overlays = ComponentTargetMap()
        self.events = ComponentEventMap()
        self.gameframe = ComponentTranslationMap()
        self.gameframe_sources = ComponentTranslationMap()
        self.close_queue: dict[int, None] = {}
        self.close_modal = False
        self.frame_resizable = False
        self.frame_width = self.frame_height = 0

    def clear(self) -> None:
        self.close_queue.clear()
        self.close_modal = False
        self.modals.clear()
        self.overlays.clear()
        self.events.clear_all()
        self.gameframe.clear()
        self.gameframe_sources.clear()
        self.top_level = -1

    def set_window_status(self, width: int, height: int, resizable: bool) -> None:
        self.frame_width, self.frame_height, self.frame_resizable = width, height, resizable

    def queue_close(self, target: int) -> None:
        self.close_queue[target] = None

    def remove_queued_close_sub(self, target: int) -> None:
        self.close_queue.pop(target, None)

    def contains_modal(self, interface: int) -> bool:
        return interface in self.modals.values()

    def contains_overlay(self, interface: int) -> bool:
        return interface in self.overlays.values()

    def contains_top_level(self, interface: int) -> bool:
        return self.top_level == interface

    def contains_gameframe(self, interface: int) -> bool:
        return interface in self.gameframe.values()

    def __contains__(self, interface: int) -> bool:
        return (self.contains_modal(interface) or self.contains_overlay(interface)
                or self.contains_top_level(interface) or self.contains_gameframe(interface))

    def has_event(self, group: int, child: int, slot: int, event_bit: int) -> bool:
        event = self.events.get(group, child, slot)
        return event is not None and bool(event.events & event_bit)

    def remove(self, target: int) -> int | None:
        interface = self.modals.pop(target, None)
        if interface is None:
            interface = self.overlays.pop(target, None)
        if interface is not None:
            self.events.clear(interface)
        return interface

    def mount(self, target: int, interface: int, *, overlay: bool) -> None:
        self.remove_queued_close_sub(target)
        mounts = self.overlays if overlay else self.modals
        mounts[target] = interface

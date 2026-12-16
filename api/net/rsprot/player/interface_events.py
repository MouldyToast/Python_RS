# OpenRune-Server: api/net/src/main/kotlin/org/rsmod/api/net/rsprot/player/InterfaceEvents.kt
from api.parsers.dumps_loader import ComponentDef
from api.player_output.interfaces import IfEvent
from engine.game.ui.user_interface_map import UserInterfaceMap


class InterfaceEvents:
    @staticmethod
    def is_enabled(ui: UserInterfaceMap, group: int, child: int, slot: int,
                   event: int, *, component: ComponentDef | None = None) -> bool:
        if slot == -1 and component is not None:
            static_mask = component.events
            # Revision 243 IF3 definitions spell out this flag separately.
            if component.raw.get("pausebutton") == "yes":
                static_mask |= IfEvent.PauseButton
            if static_mask & event:
                return True
        grant = ui.events.get(group, child, slot)
        if grant is None:
            return False
        # Revision 243 Continue buttons without children send only the null slot.
        if event == IfEvent.PauseButton and grant.start == -1 and grant.end == (1 << 31) - 1:
            return slot == -1 and bool(grant.events & event)
        return bool(grant.events & event)

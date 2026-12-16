# OpenRune-Server: api/net/src/main/kotlin/org/rsmod/api/net/rsprot/handlers/ResumePauseButtonHandler.kt
from api.player_output.interfaces import IfEvent
from api.net.rsprot.player.interface_events import InterfaceEvents
from api.player.input.resume_pause_button_input import ResumePauseButtonInput
from engine.game.entity.pathing_entity import resume_active_coroutine


class ResumePauseButtonHandler:
    @staticmethod
    def handle(player, message, players, dumps):
        active = getattr(player, "active_coroutine", None)
        if active is None or not active.is_awaiting(ResumePauseButtonInput):
            return False
        if players.get(player.slot_id) is not player or not player.logged_in:
            return True
        interface, child, sub = message
        ui = player.ui
        component = dumps.components.get((interface, child)) if dumps is not None else None
        if not InterfaceEvents.is_enabled(ui, interface, child, sub, IfEvent.PauseButton,
                                          component=component):
            return True
        target = ui.modals.get_component(interface)
        if target is None:
            target = ui.overlays.get_component(interface)
        if target is None or target in ui.close_queue:
            return True
        ui.queue_close(target)
        resume_active_coroutine(player, ResumePauseButtonInput((interface, child), sub))
        return True

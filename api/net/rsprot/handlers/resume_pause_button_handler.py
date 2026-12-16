from api.player_output.interfaces import IfEvent
from api.player.input.resume_pause_button_input import ResumePauseButtonInput
from api.player.protect.protected_access import ProtectedAccess


class ResumePauseButtonHandler:
    @staticmethod
    def handle(player, message, players):
        active = getattr(player, "active_coroutine", None)
        if not isinstance(active, ProtectedAccess):
            return False
        if players.get(player.player_index) is not player or not player.logged_in:
            return True
        interface, child, sub = message
        component = (interface, child)
        if not player.ui.contains_modal(interface):
            return True
        if not player.ui.has_event(interface, child, sub, IfEvent.PauseButton):
            return True
        active.resume(ResumePauseButtonInput(component, sub))
        return True

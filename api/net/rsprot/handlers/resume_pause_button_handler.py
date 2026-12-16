from api.player_output.interfaces import IfEvent
from api.player.input.resume_pause_button_input import ResumePauseButtonInput
from engine.game.entity.pathing_entity import resume_active_coroutine


class ResumePauseButtonHandler:
    @staticmethod
    def handle(player, message, players):
        active = getattr(player, "active_coroutine", None)
        if active is None or not active.is_awaiting(ResumePauseButtonInput):
            return False
        if players.get(player.player_index) is not player or not player.logged_in:
            return True
        interface, child, sub = message
        if not player.ui.contains_modal(interface):
            return True
        if not player.ui.has_event(interface, child, sub, IfEvent.PauseButton):
            return True
        resume_active_coroutine(player, ResumePauseButtonInput((interface, child), sub))
        return True

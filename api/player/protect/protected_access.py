"""Suspend an interaction on one player's modal and resume it exactly once."""
from api.player.input.resume_pause_button_input import ResumePauseButtonInput


class ProtectedAccess:
    def __init__(self, player, action):
        self.player = player
        self.action = action(self)
        self.waiting = None

    @property
    def is_suspended(self):
        return self.waiting is not None

    def pause_button(self):
        return (yield ResumePauseButtonInput)

    def resume(self, value=None):
        if self.waiting is not None and not isinstance(value, self.waiting):
            return
        self.player.active_coroutine = None
        self.waiting = None
        try:
            self.waiting = self.action.send(value)
        except StopIteration:
            return
        self.player.active_coroutine = self

    def cancel(self):
        if self.player.active_coroutine is self:
            self.player.active_coroutine = None
        self.waiting = None
        self.action.close()


def cancel_active_coroutine(player):
    active = getattr(player, "active_coroutine", None)
    if isinstance(active, ProtectedAccess):
        active.cancel()

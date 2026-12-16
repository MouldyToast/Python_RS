"""Protected access to player actions and modal input."""

from engine.game.player_queue import is_delayed


class ProtectedAccessLauncher:
    def launch(self, player, block):
        if not getattr(player, "pending_shutdown", False):
            coroutine = getattr(player, "active_coroutine", None)
            if (is_delayed(player) or getattr(player, "open_modal_ifaces", None)
                    or getattr(coroutine, "is_suspended", False)):
                return False
        block()
        return True

    def launch_modal(self, player, action):
        from api.player.protect.protected_access import ProtectedAccess

        def start():
            ProtectedAccess(player, action).resume()

        return self.launch(player, start)

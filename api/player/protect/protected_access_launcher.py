"""Protected access to player actions and modal input."""
from api.player.protect.protected_access import ProtectedAccess
from engine.game.entity import pathing_entity
from engine.game.player_queue import is_delayed


class ProtectedAccessLauncher:
    def launch(self, player, block):
        return self.with_protected_access(player, block)

    @staticmethod
    def with_protected_access(player, block):
        if not getattr(player, "pending_shutdown", False):
            coroutine = getattr(player, "active_coroutine", None)
            if (is_delayed(player) or getattr(player, "open_modal_ifaces", None)
                    or getattr(coroutine, "is_suspended", False)):
                return False
        pathing_entity.launch(player, lambda coroutine: block(ProtectedAccess(player, coroutine)))
        return True

# OpenRune-Server: api/player/src/main/kotlin/org/rsmod/api/player/protect/ProtectedAccessLauncher.kt
"""Protected access to player actions and modal input."""
from api.player.protect.protected_access import ProtectedAccess
from engine.game.entity import pathing_entity


class ProtectedAccessLauncher:
    def launch(self, player, block):
        return self.with_protected_access(player, block)

    @staticmethod
    def with_protected_access(player, block):
        if player.is_access_protected:
            return False
        pathing_entity.launch(player, lambda coroutine: block(ProtectedAccess(player, coroutine)))
        return True

    def launch_lenient(self, player, block):
        pathing_entity.launch(player, lambda coroutine: block(ProtectedAccess(player, coroutine)))

    def launch_beside(self, player, block):
        active = player.active_coroutine
        if active is None or not active.is_suspended:
            self.launch_lenient(player, block)
            return
        pathing_entity.launch_beside(player, lambda coroutine: block(ProtectedAccess(player, coroutine)))

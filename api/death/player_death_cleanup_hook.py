from typing import Protocol


class PlayerDeathCleanupHook(Protocol):
    def cleanup(self, player) -> None: ...

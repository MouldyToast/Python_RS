from typing import Protocol


class PlayerDeathCleanupHook(Protocol):
    def on_death(self, player) -> None: ...

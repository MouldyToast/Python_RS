from typing import Protocol

from api.player.player import Player


class PlayerPostTickHook(Protocol):
    def on_post_tick(self, player: Player) -> None: ...

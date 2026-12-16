from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from api.player.player import Player


class NpcDropReceiveHook(Protocol):
    def try_receive(self, receiver: Player, obj: int, count: int) -> bool: ...

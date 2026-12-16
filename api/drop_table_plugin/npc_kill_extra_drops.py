from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from api.player.player import Player
    from engine.game.npc_world import Npc


class NpcKillExtraDrops(Protocol):
    def drops(self, player: Player, npc: Npc) -> list[tuple[int, int]]: ...

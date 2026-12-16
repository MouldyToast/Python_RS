from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from engine.map.coord_grid import CoordGrid

if TYPE_CHECKING:
    from api.npc.combat_npc_defs import NpcCombatDef
    from api.player.player import Player
    from engine.game.npc_world import Npc


@dataclass(frozen=True, slots=True)
class NpcDeathKillContext:
    hero: Player
    npc: Npc
    defs: NpcCombatDef
    drop_coords: CoordGrid


class NpcDeathKillHook(Protocol):
    priority: int = 0

    def on_kill(self, context: NpcDeathKillContext) -> None: ...

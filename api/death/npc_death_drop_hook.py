from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from api.death.npc_death_kill_hook import NpcDeathKillContext
from engine.game.obj_type_decoder import ObjTypeData
from engine.map.coord_grid import CoordGrid

if TYPE_CHECKING:
    from api.player.player import Player


@dataclass(frozen=True, slots=True)
class NpcDeathDropContext:
    hero: Player
    drop_type: ObjTypeData
    drop_coords: CoordGrid


class NpcDeathDropHook(Protocol):
    def try_consume(self, context: NpcDeathDropContext) -> bool: ...

    def suppresses_drop_table(self, context: NpcDeathKillContext) -> bool:
        return False

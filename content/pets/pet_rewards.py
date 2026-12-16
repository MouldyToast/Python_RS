import logging
from typing import Callable

from content.pets.pet import award_pet_item
from engine.game.npc_world import NpcWorld
from engine.module.injector import singleton

logger = logging.getLogger("rsprox.combat")


@singleton
class PetRewards:
    def __init__(self, world: NpcWorld, add_item: Callable[[object, int], int]):
        self.world = world
        self.add_item = add_item

    def give(self, player, obj: int) -> bool:
        result = award_pet_item(player, self.world, self.add_item, obj)
        if result is None:
            return False
        log = logger.warning if result == "lost" else logger.info
        log("[%s] pet item %s: %s", player.username, obj, result)
        return True

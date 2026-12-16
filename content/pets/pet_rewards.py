from typing import Callable

from content.pets.pet import award_pet_item
from engine.game.npc_world import NpcWorld


class PetRewards:
    def __init__(self, world: NpcWorld, add_item: Callable[[object, int], int]):
        self.world = world
        self.add_item = add_item

    def award(self, player, item):
        return award_pet_item(player, self.world, self.add_item, item)

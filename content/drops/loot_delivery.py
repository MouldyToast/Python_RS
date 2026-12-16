"""Deliver rolled loot through the pet, consumption and ground item paths."""

import logging
from collections.abc import Set

from api.combat.death.npc_death_hooks import NpcDeathDropContext, NpcDeathDropHook
from engine.module.injector import Provider
from engine.game.ground_obj import GroundObjRegistry
from content.pets.pet_rewards import PetRewards
from content.pets.pet_defs import BY_ITEM_ID

logger = logging.getLogger("rsprox.combat")


class LootDelivery:
    def __init__(self, ground: GroundObjRegistry, pets: PetRewards,
                 death_drop_hooks: Provider[Set[NpcDeathDropHook]]):
        self.ground = ground
        self.pets = pets
        self.death_drop_hooks = death_drop_hooks

    def give(self, context, drops):
        for obj_id, count in drops:
            if _try_award_pet_drop(context.hero, self.pets, obj_id, context.npc.name):
                continue
            drop = NpcDeathDropContext(context.hero, obj_id, count, context.drop_coords)
            if any(hook.try_consume(drop) for hook in self.death_drop_hooks.get()):
                continue
            self.ground.spawn_and_send(context.hero, obj_id, count, *context.drop_coords)


def _try_award_pet_drop(session, pets, obj_id, npc_name=""):
    """If obj_id is a pet item, run the follower/inventory/message
    flow via award_pet_item.  Returns True if handled (caller skips
    ground spawn), False if not a pet item."""
    if obj_id not in BY_ITEM_ID:
        return False

    result = pets.award(session, obj_id)
    if result is None:
        return False

    pet_def = BY_ITEM_ID[obj_id]
    tag = f"{npc_name} → {pet_def.display_name}"
    if result == "already_owned":
        logger.info(f"[{session.username}] boss pet already owned "
                    f"({tag})")
    elif result == "spawned":
        logger.info(f"[{session.username}] boss pet spawned as "
                    f"follower ({tag})")
    elif result == "inventory":
        logger.info(f"[{session.username}] boss pet to inventory "
                    f"({tag})")
    elif result == "lost":
        logger.warning(f"[{session.username}] boss pet LOST - inv "
                       f"full ({tag})")
    return True

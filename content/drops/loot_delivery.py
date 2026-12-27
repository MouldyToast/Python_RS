"""Deliver rolled loot through the pet, consumption and ground item paths."""

import logging

from api.combat.death.npc_death_hooks import NpcDeathDropContext
from engine.game.ground_obj import get_ground_objs
from content.pets.pet import award_pet_item
from content.pets.pet_defs import BY_ITEM_ID

logger = logging.getLogger("rsprox.combat")


def give(server, context, drops):
    for obj_id, count in drops:
        if _try_award_pet_drop(context.hero, server, obj_id, context.npc.name):
            continue
        drop = NpcDeathDropContext(context.hero, obj_id, count, context.drop_coords)
        if any(hook.try_consume(drop) for hook in server.npc_death_hooks.drop_hooks):
            continue
        get_ground_objs().add(obj_id, count, *context.drop_coords,
                              level=context.npc.level, area=getattr(context.npc, "private_area", None),
                              tick=getattr(server, "tick", 0), recipients=frozenset({context.hero.username}))


def _try_award_pet_drop(session, server, obj_id, npc_name=""):
    """If obj_id is a pet item, run the follower/inventory/message
    flow via award_pet_item.  Returns True if handled (caller skips
    ground spawn), False if not a pet item."""
    if obj_id not in BY_ITEM_ID:
        return False

    result = award_pet_item(session, server, obj_id)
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

"""Deliver rolled loot through the pet, consumption and ground item paths."""

import logging

from api.combat.death.npc_death_hooks import NpcDeathDropContext
from api.instances.instance_region import in_instance_area
from engine.game.ground_obj import get_ground_objs
from content.pets.pet import award_pet_item
from content.pets.pet_defs import BY_ITEM_ID

logger = logging.getLogger("rsprox.combat")


# NpcDrops.dropLifetime. Private areas specify their own lifetime.
RECORDED_DROP_TICKS = {**dict.fromkeys(range(6798, 6808), 18_000),
                       1583: 100, 1591: 100, 7536: 500, 7959: 500}


def give(server, context, drops):
    area = getattr(context.npc, "private_area", None)
    ordinary = area is None and not in_instance_area(context.drop_coords[0])
    for obj_id, count in drops:
        if _try_award_pet_drop(context.hero, server, obj_id, context.npc.name):
            continue
        drop = NpcDeathDropContext(context.hero, obj_id, count, context.drop_coords)
        if any(hook.try_consume(drop) for hook in server.npc_death_hooks.drop_hooks):
            continue
        get_ground_objs().add(obj_id, count, *context.drop_coords,
                              level=context.npc.level, area=area,
                              despawn_ticks=RECORDED_DROP_TICKS.get(obj_id, 200) if ordinary else -1,
                              reveal_after=100 if ordinary else None,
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

CROCODILE = 11705
SPAWNS = ((3946, 5274), (3925, 5285), (3946, 5285), (3925, 5274))
SPAWN_INTERVAL = 27
MAX_ALIVE = 2
EAT_INTERVAL = 3
EAT_AMOUNT = 8
WATER_LOSS = 15


def clear(npcs, instance, state):
    for croc in npcs.members(instance.id, lives=state["crocs"]):
        npcs.remove(instance, croc)
    state["crocs"].clear()


def tick(npcs, world, instance, state, elapsed, sync_palm):
    alive = [npc for npc in npcs.members(instance.id, lives=state["crocs"]) if npc.hp > 0]
    state["crocs"] = {npc.life_id for npc in alive}
    if len(alive) < MAX_ALIVE and elapsed % SPAWN_INTERVAL == 0:
        tile = SPAWNS[(elapsed // SPAWN_INTERVAL - 1) % len(SPAWNS)]
        croc = npcs.spawn(instance, CROCODILE, *tile)
        if croc is not None:
            croc.max_hp = croc.max_hp or 30
            croc.hp = croc.max_hp
            state["crocs"].add(croc.life_id)

    for croc in alive:
        palm = npcs.find(instance.id, state["palm"])
        if palm is None:
            return
        x, z = palm.cur_x, palm.cur_z
        if x - 2 <= croc.cur_x <= x + 5 and z - 2 <= croc.cur_z <= z + 5:
            if elapsed % EAT_INTERVAL == 0 and state["water"]:
                bite = min(EAT_AMOUNT, state["water"])
                state["water"] -= bite
                palm.hitsplats.append((WATER_LOSS, bite, 0))
                sync_palm(instance, state)
        elif croc.target_index is None:
            dx = (x + 2 > croc.cur_x) - (x + 2 < croc.cur_x)
            dz = (z + 2 > croc.cur_z) - (z + 2 < croc.cur_z)
            world.step_npc(croc, dx, dz)

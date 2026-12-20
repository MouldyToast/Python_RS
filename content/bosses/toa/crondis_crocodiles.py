from random import choice, randint

CROCODILE = 11705
WALL = 45434
SE, NW, NE, SW = (3946, 5274), (3925, 5285), (3946, 5285), (3925, 5274)
SIDES = (
    ((SE, NW, NE, SW), ((3950, 5273, 0), (3948, 5271, 1))),
    ((SW, NE, NW, SE), ((3922, 5273, 2), (3924, 5271, 1))),
    ((NW, SE, SW, NE), ((3922, 5287, 2), (3923, 5289, 3))),
)
MAX_ALIVE = 8
WAKE_TICKS = 4
RESET_SOONER = 10
EAT_INTERVAL = 3
EAT_AMOUNT = 8
WATER_LOSS = 15


class CrondisCrocodiles:
    def __init__(self, instance, npcs, locs):
        self.instance = instance
        self.npcs = npcs
        self.room = instance.toa_raid.room_states["crondis"]
        self.spawns, walls = choice(SIDES)
        for x, z, angle in walls:
            locs.place_loc(*instance.region.to_instance(x, z), 0, WALL, 10, angle)
        self.next_wave = randint(46, 50)
        self.wake_at = {}

    def clear(self):
        for croc in self.npcs.members(self.instance.id, lives=self.wake_at):
            self.npcs.remove(self.instance, croc)
        self.wake_at.clear()

    def reset(self):
        self.clear()
        self.next_wave = randint(46, 50) - RESET_SOONER

    def forget(self, npc):
        self.wake_at.pop(npc.life_id, None)

    def _spawn_wave(self, elapsed, palm):
        size = self.room.team_size
        tiles = self.spawns[:(size + 1) // 2]
        wave = self.npcs.spawn_group(self.instance, ((CROCODILE, *tile) for tile in tiles))
        for croc in wave or ():
            croc.max_hp = croc.max_hp or 30
            croc.hp = croc.max_hp
            if palm is not None:
                croc.face_tile(palm.cur_x + palm.size // 2, palm.cur_z + palm.size // 2)
            self.wake_at[croc.life_id] = elapsed + WAKE_TICKS

    def tick(self, world, state, elapsed, sync_palm):
        palm = self.npcs.find(self.instance.id, state["palm"])
        members = self.npcs.members(self.instance.id, lives=self.wake_at)
        self.wake_at = {npc.life_id: self.wake_at[npc.life_id] for npc in members}
        if elapsed >= self.next_wave:
            self.next_wave = elapsed + randint(46, 50)
            if len(members) < MAX_ALIVE:
                self._spawn_wave(elapsed, palm)

        for croc in members:
            if croc.dead or croc.hp <= 0 or elapsed < self.wake_at[croc.life_id]:
                continue
            if palm is None:
                return
            x, z = palm.cur_x, palm.cur_z
            if x - 2 <= croc.cur_x <= x + 5 and z - 2 <= croc.cur_z <= z + 5:
                if elapsed % EAT_INTERVAL == 0 and state["water"]:
                    bite = min(EAT_AMOUNT, state["water"])
                    state["water"] -= bite
                    palm.hitsplats.append((WATER_LOSS, bite, 0))
                    sync_palm(self.instance, state)
            elif croc.target_index is None:
                dx = (x + 2 > croc.cur_x) - (x + 2 < croc.cur_x)
                dz = (z + 2 > croc.cur_z) - (z + 2 < croc.cur_z)
                world.step_npc(croc, dx, dz)

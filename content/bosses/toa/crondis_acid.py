from dataclasses import dataclass
from random import randint, sample

from api.player_output.map_effects import spotanim_map_for
from content.bosses.toa.toa_mechanics import challenge_targets

# Source x, z, direction along z.
BASES = ((3941, 5303, -1), (3927, 5303, -1), (3941, 5257, 1), (3927, 5257, 1))
STATUE = 45414
ORB = 45403
ORB_SOUND = 4424
SPLASH = 2129
LENGTH = 10
INTERVAL = 5
TRAIL_DELAY = 2
TRAIL_TICKS = 6


@dataclass(frozen=True, slots=True)
class Trail:
    x: int
    z: int
    direction: int
    start: int

    def reaches(self, player, tick):
        distance = (player.cur_z - self.z) * self.direction
        if player.cur_x != self.x or not 1 <= distance <= LENGTH:
            return False
        first = self.start + 1 + (distance - 1) // 3
        return first <= tick < first + 2

    def splash(self, viewers):
        for step in range(1, LENGTH + 1):
            spotanim_map_for(viewers, SPLASH, self.x, self.z + self.direction * step, 0,
                             delay=10 * step)


class CrondisAcid:
    def __init__(self, manager, instance, world, hazards):
        self.manager = manager
        self.instance = instance
        self.world = world
        self.hazards = hazards
        self.trails = []
        for sx in (3929, 3943):
            for sz, angle in ((5255, 0), (5304, 2)):
                x, z = instance.region.to_instance(sx, sz)
                world.place_loc(x, z, 0, STATUE, 10, angle)

    def clear(self):
        for trail in self.trails:
            shape, angle = self.world.live_loc_is(trail.x, trail.z, 0, ORB)
            if shape is not None:
                self.world.remove_loc(trail.x, trail.z, 0, ORB, shape, angle)
        self.trails.clear()

    def tick(self, tick):
        # The scheduled trail starts before this cycle's room tick. That
        # first tick already consumes one of its six remaining ticks.
        self.trails = [trail for trail in self.trails if tick < trail.start + TRAIL_TICKS - 1]
        viewers = self.manager._players_in(self.instance)
        for trail in self.trails:
            if trail.start == tick:
                trail.splash(viewers)
        for player in challenge_targets(self.manager, self.instance):
            if any(trail.reaches(player, tick) for trail in self.trails):
                self.hazards.hit(player, self.manager._tick(), base=4, cooldown=2)
        if tick % INTERVAL == 0:
            for sx, sz, direction in BASES:
                x, z = self.instance.region.to_instance(sx, sz)
                self.world.play_loc_sound(x + 2, z, 0, ORB_SOUND, viewers, radius=14)
                for offset in sample(range(5), randint(2, 3)):
                    self.world.place_loc(x + offset, z, 0, ORB, 10, 0, duration=3)
                    self.trails.append(Trail(x + offset, z, direction, tick + TRAIL_DELAY))

import asyncio

from content.bosses.toa.toa_mechanics import challenge_targets
from engine.game import loc_world
from engine.map.zone_loc_map import instance_items


ROW_STATUE = 45415
COLUMN_STATUE = 45414
SPEAR = 45416
ACTIVATE = {ROW_STATUE: 9563, COLUMN_STATUE: 9547}
THRUST = 9565
IDLE = 9562
WINDUP_TICKS = 3
HIT_DELAY = 1
VISIBLE_TICKS = 3
RETRACT_SECONDS = VISIBLE_TICKS * 0.6 - 0.12
CYCLE = 9

RIPPLE = ((0, 5), (1, 6), (2, 7), (3, 8), (4, 9))
BURST = ((0, 5, 6), (1, 2, 7, 8), (3, 4, 9))
CONVERGE = ((0, 9), (1, 8), (2, 7), (3, 6), (4, 5))
PATTERNS = {"sw": (BURST, 2), "se": (CONVERGE, 0), "nw": (RIPPLE, 2), "ne": (RIPPLE, 0)}


def pair_corridors(region, statues, strips):
    remaining = strips.copy()
    corridors = {key: [] for key in PATTERNS}
    for statue in statues:
        x, z = statue[:2]
        strip = min(remaining, key=lambda s: max(abs(s[0] - x), abs(s[1] - z)), default=None)
        if strip is not None:
            remaining.remove(strip)
        row = "s" if z - region.base_z < 32 else "n"
        side = "w" if x - region.base_x < 32 else "e"
        corridors[row + side].append((statue, strip))
    for key, pairs in corridors.items():
        if not pairs:
            continue
        xs = [statue[0] for statue, _ in pairs]
        middle = (min(xs) + max(xs)) / 2
        if key.startswith("s"):
            pairs.sort(key=lambda pair: (pair[0][0] <= middle, -pair[0][1]))
        else:
            pairs.sort(key=lambda pair: (pair[0][0] >= middle, pair[0][1]))
    return corridors


class CrondisSpears:
    def __init__(self, encounter, locs):
        self.encounter = encounter
        self.manager = encounter.manager
        self.instance = encounter.instance
        self.region = encounter.region
        self.hazards = encounter.state["hazards"]
        self.strips = []
        statues = []
        region = self.region
        items = instance_items(locs.loc_angles, region.base_x, region.base_z,
                               region.base_x + region.width_tiles, region.base_z + region.length_tiles, 0)
        for (x, z, _, loc), (shape, angle) in items:
            if loc in ACTIVATE:
                statues.append((x, z, shape, angle, ACTIVATE[loc]))
            elif loc == SPEAR:
                dx, dz = (0, 1) if angle in (1, 3) else (1, 0)
                tiles = tuple((x + dx * i, z + dz * i) for i in range(3))
                self.strips.append((x, z, shape, angle, tiles))
        self.corridors = pair_corridors(self.region, statues, self.strips)

    def reset(self):
        self.hide()
        for pairs in self.corridors.values():
            for statue, _ in pairs:
                self._animate(statue, IDLE)

    def hide(self):
        for strip in self.strips:
            self._retract(strip)

    def tick(self, tick_no):
        if not self.encounter.active():
            return
        for key, pairs in self.corridors.items():
            steps, phase = PATTERNS[key]
            step = (tick_no + phase) % CYCLE
            if step >= len(steps):
                continue
            for i in steps[step]:
                if i >= len(pairs):
                    continue
                statue, strip = pairs[i]
                self._animate(statue, statue[4])
                if strip is not None:
                    self.encounter.schedule(WINDUP_TICKS, self._strike, statue, strip, cleanup=True)

    def _animate(self, statue, animation):
        x, z, shape, angle, _ = statue
        for player in self.manager._players_in(self.instance):
            loc_world._send_loc_anim_to(player, x, z, 0, shape, angle, animation)

    def _strike(self, statue, strip):
        if not self.encounter.active():
            self._animate(statue, IDLE)
            return
        x, z, shape, angle, tiles = strip
        for player in self.manager._players_in(self.instance):
            loc_world._send_loc_add_to(player, SPEAR, x, z, 0, shape, angle)
            loc_world._send_loc_anim_to(player, x, z, 0, shape, angle, THRUST)
        self.encounter.schedule(HIT_DELAY, self._damage, tiles)
        self.encounter.schedule(VISIBLE_TICKS, self._animate, statue, IDLE, cleanup=True)
        retract = self.encounter.bind(self._retract, strip, cleanup=True)
        asyncio.get_event_loop().call_later(RETRACT_SECONDS, retract)

    def _damage(self, tiles):
        for player in challenge_targets(self.manager, self.instance):
            if (player.cur_x, player.cur_z) in tiles:
                self.hazards.hit(player, self.manager._tick(), base=4, cooldown=3)

    def _retract(self, strip):
        if self.encounter.current():
            x, z, shape, angle, _ = strip
            for player in self.manager._players_in(self.instance):
                loc_world._send_loc_del_to(player, x, z, 0, shape, angle)

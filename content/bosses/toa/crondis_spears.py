import asyncio
import random
from functools import partial

from api.combat.hit.player_hit_processor import apply_typeless_hit
from content.bosses.toa.toa_mechanics import challenge_targets
from content.bosses.toa.toa_scaling import EncounterStage
from engine.game import loc_world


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


def hit_players(players, tiles):
    for player in players:
        if (player.cur_x, player.cur_z) in tiles:
            apply_typeless_hit(player, random.randint(4, 9))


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
    def __init__(self, manager, instance, state):
        self.manager = manager
        self.instance = instance
        self.region = instance.region
        self.state = state
        self.room = instance.toa_raid.room_states["crondis"]
        self.strips = []
        statues = []
        loader = manager._regions_backend._map_loader
        for (x, z, level, loc), (shape, angle) in loader.loc_angles.items():
            if level != 0 or not self.region.contains(x, z):
                continue
            if loc in ACTIVATE:
                statues.append((x, z, shape, angle, ACTIVATE[loc]))
            elif loc == SPEAR:
                dx, dz = (0, 1) if angle in (1, 3) else (1, 0)
                tiles = tuple((x + dx * i, z + dz * i) for i in range(3))
                self.strips.append((x, z, shape, angle, tiles))
        self.corridors = pair_corridors(self.region, statues, self.strips)

    def _current(self):
        instance = self.instance
        raid = instance.toa_raid
        return (self.manager.session_for_id(instance.id) is instance and instance.region is self.region
                and raid.current_room == "crondis" and raid.room_states["crondis"] is self.room
                and raid.game_state.get("crondis") is self.state)

    def _active(self, attempt):
        return (self._current() and self.room.stage == EncounterStage.STARTED
                and self.instance.toa_raid.team_deaths == attempt)

    def hide(self):
        for strip in self.strips:
            self._retract(strip)

    def tick(self, tick_no):
        if self.room.stage != EncounterStage.STARTED:
            return
        attempt = self.instance.toa_raid.team_deaths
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
                    self.manager.schedule(WINDUP_TICKS, partial(self._strike, attempt, statue, strip))

    def _animate(self, statue, animation):
        x, z, shape, angle, _ = statue
        for player in self.manager._players_in(self.instance):
            loc_world._send_loc_anim_to(player, x, z, 0, shape, angle, animation)

    def _strike(self, attempt, statue, strip):
        if not self._active(attempt):
            self._reset(statue)
            return
        x, z, shape, angle, tiles = strip
        for player in self.manager._players_in(self.instance):
            loc_world._send_loc_add_to(player, SPEAR, x, z, 0, shape, angle)
            loc_world._send_loc_anim_to(player, x, z, 0, shape, angle, THRUST)
        self.manager.schedule(HIT_DELAY, partial(self._damage, attempt, tiles))
        asyncio.get_event_loop().call_later(RETRACT_SECONDS, partial(self._retract, strip))
        self.manager.schedule(VISIBLE_TICKS, partial(self._reset, statue))

    def _damage(self, attempt, tiles):
        if self._active(attempt):
            hit_players(challenge_targets(self.manager, self.instance), tiles)

    def _retract(self, strip):
        if self._current():
            x, z, shape, angle, _ = strip
            for player in self.manager._players_in(self.instance):
                loc_world._send_loc_del_to(player, x, z, 0, shape, angle)

    def _reset(self, statue):
        if self._current():
            self._animate(statue, IDLE)

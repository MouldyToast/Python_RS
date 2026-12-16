"""Zulrah's movement, tail strikes, venom clouds, and snakelings."""

from random import randrange, random, randint

from api.bosses.runtime.instance_encounter import start_instance_encounter
from api.combat.combat_commons import HitType, IncomingHit
from api.mechanics.toxins.player_poison import try_venom
from api.npc.combat_npc_defs import _ensure_npc_hp
from api.player_output.output import _send_proj_anim, _synth_sound
from api.player.player_extensions import clear_route
from engine.game.entity.util.pathing_entity_common import exact_move
from engine.game.entity.pathing_entity import delay
from engine.routefinder.line_validator import has_line_of_sight, has_line_of_walk

from .rotations import ROTATIONS, ROTATION_PHASES


FORMS = {"green": 2042, "red": 2043, "blue": 2044}
POSITIONS = {
    "middle": (2266, 3073),
    "south": (2266, 3062),
    "west": (2256, 3071),
    "east": (2276, 3071),
}
SAFE_TILES = {(x, 3072) for x in (2263, 2264, 2272, 2273)}
CLOUD = 11700


class ZulrahFight:
    def __init__(self, manager, encounters, equipment, instance, player, npc, pick=None):
        self.manager = manager
        self.encounters = encounters
        self.equipment = equipment
        self.instance = instance
        self.region = instance.region
        self.player = player
        self.npc = npc
        self.pick = pick or (lambda: randrange(len(ROTATIONS)))
        self.rotation = self.pick()
        self.started_at = manager._tick()
        self.clouds = {}
        self.snakelings = []
        self.tail_target = None
        self.tail_animation = 5807
        self.closed = False
        self.run = None

    def start(self):
        if self.run is not None or self.closed:
            return
        _ensure_npc_hp(self.manager.npc_combat, self.npc)
        self.run = start_instance_encounter(
            self.manager, self.encounters, self.equipment, self.instance, self.player, self.npc,
            self.phase_order(), script=self, on_close=self._cleanup,
        )

    def phase_order(self):
        yield "opening"
        while True:
            yield from ROTATION_PHASES[self.rotation]
            yield "closing"
            self.rotation = self.pick()

    def begin(self, run):
        self.npc.anim_id = 5071
        run.encounter.invulnerable = True
        run.schedule(4, lambda: self._clear_invulnerability(run))

    def close(self):
        if self.run is not None:
            self.run.close()
        else:
            self._cleanup()

    def _cleanup(self):
        if self.closed:
            return
        self.closed = True
        if self.manager.regions.get(self.instance.id) is self.region:
            for x, z in self.clouds:
                self.manager.loc_world.remove_loc(x - 1, z - 1, self.npc.level, CLOUD, 10, 0)
        self.clouds.clear()
        for npc in self.snakelings:
            self._remove_snakeling(npc)
        self.snakelings.clear()

    @staticmethod
    def _clear_invulnerability(run):
        run.encounter.invulnerable = False

    def dive(self):
        self.npc.anim_id = 5072
        self.npc.face_index = -1
        self.run.encounter.invulnerable = True
        for hit in self.player.combat.pending_hits:
            if hit.target_index == self.npc.slot_id:
                hit.delay = max(hit.delay, 7)
        if self.player.combat.target_index == self.npc.slot_id:
            self.player.combat.target_index = None
            self.player.combat.cast_spell = None
        interaction = self.player.interaction
        if interaction is not None and interaction.target_npc is self.npc:
            self.player.interaction = None

    def resurface(self, next_phase):
        npc = self.npc
        npc.type_id = FORMS[next_phase.form]
        npc.defn = self.manager.npc_world.entity_defs.npcs.get(npc.type_id)
        tile = self.instance.placement.to_instance(self.region, *POSITIONS[next_phase.place])
        self.manager.npc_world.telejump(npc, *tile)
        npc.anim_id = 5073
        npc.face_index = self.player.slot_id
        _synth_sound(self.player, 2496)
        self.run.schedule(3, lambda: self._clear_invulnerability(self.run))

    def normal_attack_style(self, style):
        if style == "magic":
            style = "ranged" if random() < 0.3 else "magic"
        elif self.manager._tick() - self.started_at >= 300 and random() >= 0.9:
            style = "magic"
        return style

    def face_player(self):
        self.npc.face_index = self.player.slot_id

    def venom_on_arrival(self, hit):
        if hit.damage > 0:
            self.run.schedule(hit.land_tick - self.manager._tick(), self._apply_venom)

    def _apply_venom(self):
        try_venom(self.player, self.manager._tick())

    def can_see(self, x, z):
        npc = self.npc
        return has_line_of_sight(self.manager.npc_world.collision, npc.level,
                                 npc.cur_x, npc.cur_z, x, z, npc.size, npc.size)

    def aim_tail(self):
        player, npc = self.player, self.npc
        self.tail_target = (player.cur_x, player.cur_z)
        npc.face_tile(*self.tail_target)
        x, z = self.instance.placement.to_source(self.region, *self.tail_target)
        boss_x, _ = self.instance.placement.to_source(self.region, npc.cur_x, npc.cur_z)
        north = z >= 3074
        anim = None
        if x < boss_x - 1:
            anim = 5807 if north else 5806
        elif x > boss_x + 5:
            anim = 5806 if north else 5807
        elif z != 3078:
            anim = 5806 if x >= 2268 else 5807
        if anim is not None:
            npc.anim_id = anim
        self.tail_animation = anim or 5807

    def strike_tail(self, second=False):
        player = self.player
        x, z = player.cur_x, player.cur_z
        tx, tz = self.tail_target
        static_tile = self.instance.placement.to_source(self.region, x, z)
        first_swing_safe = not second and self.rotation < 2 and static_tile == (2274, 3077)
        _synth_sound(player, 2720)
        if (max(abs(x - tx), abs(z - tz)) <= 1 and static_tile not in SAFE_TILES
                and not first_swing_safe and self.can_see(tx, tz)):
            self.damage(randint(20, 30))
            tick = self.manager._tick()
            self.knock_back(x, z)
            clear_route(player)
            delay(player, 5)
            try_venom(player, tick)

    def knock_back(self, x, z):
        target = x
        distance = 2 if self.tail_animation == 5806 else 1
        collision = self.manager.npc_world.collision
        for _ in range(distance):
            if not has_line_of_walk(collision, self.npc.level, target, z, target + 1, z):
                break
            target += 1
        if target != x:
            exact_move(self.player, x, z, target, z, 0, 30, 512)
        self.player.player_info_state.set_sequence(1157)

    def damage(self, amount):
        self.player.combat.incoming_hits.append(
            IncomingHit(self.npc.slot_id, amount, self.manager._tick(), HitType.TYPELESS)
        )

    def spit(self, kind, coords):
        npc = self.npc
        npc.anim_id = 5069
        _synth_sound(self.player, 790 if kind == "clouds" else 788)
        for index in range(0, len(coords), 2):
            sx, sz = coords[index:index + 2]
            x, z = self.instance.placement.to_instance(self.region, sx, sz)
            cloud = kind == "clouds"
            start = 45 if cloud and index else 40
            end = 90 if cloud and index == 0 else 120
            travel = (368, 20, start, 10 if start == 45 else 0, end - start, 0, 0)
            npc.face_tile(x, z)
            _send_proj_anim(self.player, 1045 if cloud else 1047, travel, end,
                           0, npc.cur_x + npc.size // 2, npc.cur_z + npc.size // 2,
                           0, x - int(cloud), z - int(cloud), npc.level)
            if cloud:
                self.run.schedule(end // 30, lambda x=x, z=z: self.cloud(x, z))
            else:
                self.run.schedule(4, lambda x=x, z=z: self.snakeling(x, z))

    def cloud(self, x, z):
        key = (x, z)
        expires = self.manager._tick() + 30
        if key not in self.clouds:
            self.manager.loc_world.place_loc(x - 1, z - 1, self.npc.level, CLOUD, 10, 0)
            self.run.schedule(1, lambda: self.tick_cloud(key))
        self.clouds[key] = expires
        _synth_sound(self.player, 1930)

    def tick_cloud(self, key):
        x, z = key
        if max(abs(self.player.cur_x - x), abs(self.player.cur_z - z)) <= 1:
            self.damage(randint(1, 4))
        if self.manager._tick() >= self.clouds[key]:
            del self.clouds[key]
            self.manager.loc_world.remove_loc(x - 1, z - 1, self.npc.level, CLOUD, 10, 0)
            _synth_sound(self.player, 795 + randrange(2))
        else:
            self.run.schedule(1, lambda: self.tick_cloud(key))

    def snakeling(self, x, z):
        npc = self.manager.spawn_npc_raw(self.instance, 2045 + randrange(2), x, z)
        if npc is None:
            return
        npc.drops_loot = False
        npc.anim_id = 2413
        self.snakelings.append(npc)
        _synth_sound(self.player, 797)
        self.manager.npc_force_aggro(self.player, npc)

        def expire():
            if npc in self.snakelings:
                self.snakelings.remove(npc)
                self._remove_snakeling(npc)

        self.run.schedule(67, expire)

    def _remove_snakeling(self, npc):
        members = self.manager.npcs_for_instance(self.instance.id)
        if any(member is npc for member in members):
            self.manager.remove_instance_npc(self.instance, npc)

"""Zulrah's server-driven attacks and phase transitions."""

from random import randrange, random, randint

from api.bosses.dsl.boss_dsl import boss, phase, rotation
from api.bosses.runtime.effect_interpreter import EffectInterpreter
from api.bosses.runtime.encounter_registry import encounter_registry
from api.bosses.spec.damage_expr import Accuracy, Roll
from api.bosses.spec.effect import Anim, Hit, NoOp, Projectile
from api.combat.combat_commons import HitType, IncomingHit
from api.mechanics.toxins.player_poison import try_venom
from api.npc.combat_npc_defs import _ensure_npc_hp
from api.player_output.output import _send_proj_anim, _synth_sound
from engine.game.movement import clear_route, exact_move
from engine.game.player_queue import delay
from engine.routefinder.line_validator import has_line_of_walk
from content.bosses.zulrah_rotations import CLOSING, OPENING, ROTATIONS
from engine.routefinder.line_validator import has_line_of_sight


FORMS = {"green": 2042, "red": 2043, "blue": 2044}
POSITIONS = {
    "middle": (2266, 3073),
    "south": (2266, 3062),
    "west": (2256, 3071),
    "east": (2276, 3071),
}
SAFE_TILES = {(x, 3072) for x in (2263, 2264, 2272, 2273)}
CLOUD = 11700
npc_ids = list(FORMS.values())

# The instance controller owns the clock. Legacy retaliation has no attack.
spec = boss(
    "npc.snakeboss_boss_ranged", "npc.snakeboss_boss_melee",
    "npc.snakeboss_boss_magic",
    abilities={"idle": NoOp},
    phases={"idle": phase(selector=rotation("idle"))},
)


class ZulrahFight:
    def __init__(self, manager, server, instance, player, npc, pick=None):
        self.manager = manager
        self.server = server
        self.instance = instance
        self.player = player
        self.npc = npc
        self.pick = pick or (lambda: randrange(len(ROTATIONS)))
        self.rotation = self.pick()
        self.phases = iter((*ROTATIONS[self.rotation], CLOSING))
        self.actions = iter(())
        self.started_at = manager._tick()
        self.clouds = {}
        self.snakelings = []
        self.tail_target = None
        self.tail_animation = 5807
        self.closed = False
        npc.movement_locked = True
        _ensure_npc_hp(server.combat_system.npc_combat, npc)
        self.encounter = encounter_registry.of(
            npc, encounter_registry.lookup(npc.type_id),
        )

    def start(self):
        self.npc.anim_id = 5071
        self.encounter.invulnerable = True
        self.manager.schedule(4, self._clear_invulnerability)
        self.actions = self._steps(OPENING)
        self.manager.schedule(11, self.advance)

    def active(self):
        return (
            not self.closed and self.player.hp > 0 and not self.npc.dead
            and self.npc.hp > 0
            and self.player.cur_level == self.npc.level
            and self.instance.region.contains(self.player.cur_x, self.player.cur_z)
            and self.manager.session_for_player(self.player) is self.instance
            and self.manager.instance_for_npc(self.npc) == self.instance.id
        )

    def close(self):
        if self.closed:
            return
        self.closed = True
        for x, z in self.clouds:
            self.server.loc_world.remove_loc(x - 1, z - 1, self.npc.level, CLOUD, 10, 0)
        self.clouds.clear()
        for npc in self.snakelings:
            self.manager.remove_instance_npc(self.instance, npc)
        self.snakelings.clear()

    def advance(self):
        if not self.active():
            self.close()
            return
        action = next(self.actions, None)
        if action is None:
            next_phase = next(self.phases, None)
            if next_phase is None:
                self.rotation = self.pick()
                self.phases = iter((*ROTATIONS[self.rotation], CLOSING))
                next_phase = next(self.phases)
            self.actions = self._transition(next_phase)
            action = next(self.actions)
        self.manager.schedule(action(), self.advance)

    def _transition(self, next_phase):
        yield self.dive
        yield lambda: self.resurface(next_phase)
        yield from self._steps(next_phase)

    def _clear_invulnerability(self):
        if self.active():
            self.encounter.invulnerable = False

    def dive(self):
        self.npc.anim_id = 5072
        self.npc.face_index = -1
        self.encounter.invulnerable = True
        for hit in self.player.combat.pending_hits:
            if hit.target_index == self.npc.index:
                hit.delay = max(hit.delay, 7)
        if self.player.combat.target_index == self.npc.index:
            self.player.combat.target_index = None
            self.player.combat.cast_spell = None
        interaction = self.player.interaction
        if interaction is not None and interaction.target_npc is self.npc:
            self.player.interaction = None
        return 3

    def resurface(self, next_phase):
        npc = self.npc
        npc.type_id = FORMS[next_phase.form]
        npc.defn = self.server.entity_defs.npcs.get(npc.type_id)
        tile = self.instance.region.to_instance(*POSITIONS[next_phase.place])
        self.server.npc_world.telejump(npc, *tile)
        npc.anim_id = 5073
        npc.face_index = self.player.player_index
        _synth_sound(self.player, 2496)
        self.manager.schedule(3, self._clear_invulnerability)
        return 3

    def _steps(self, current_phase):
        spits = {"clouds", "snakeling"}
        for index, (kind, *args) in enumerate(current_phase.steps):
            if kind in ("ranged", "magic"):
                for _ in range(args[0]):
                    yield lambda style=kind: self.normal_attack(style)
            elif kind == "jad":
                first, count = args
                other = "magic" if first == "ranged" else "ranged"
                for attack in range(count):
                    yield lambda style=(first if attack % 2 == 0 else other): self.attack(style)
            elif kind == "melee":
                yield self.aim_tail
                yield self.strike_tail
                yield self.aim_tail
                yield lambda: self.strike_tail(second=True)
            elif kind == "wait":
                yield lambda duration=args[0]: duration
            else:
                yield lambda kind=kind, tiles=args[0]: self.spit(kind, tiles)
                following = current_phase.steps[index + 1][0] if index + 1 < len(current_phase.steps) else None
                if kind in spits and following not in spits and following != "wait":
                    yield lambda: 1

    def normal_attack(self, style):
        if style == "magic":
            style = "ranged" if random() < 0.3 else "magic"
        elif self.manager._tick() - self.started_at >= 300 and random() >= 0.9:
            style = "magic"
        return self.attack(style)

    def attack(self, style):
        npc, player = self.npc, self.player
        combat = self.server.combat_system
        tick = self.manager._tick()
        engine = EffectInterpreter(
            combat.equipment, player, player.combat, npc,
            combat.npc_combat.get(npc.type_id), encounter_registry.lookup(npc.type_id),
            self.encounter, tick,
        )
        npc.face_index = player.player_index
        engine.run(Anim(5069))
        if self.can_see(player.cur_x, player.cur_z):
            graphic, launch, impact = (1044, 213, 224) if style == "ranged" else (1046, 162, 163)
            _synth_sound(player, launch)
            _synth_sound(player, impact, delay=90)
            engine.run(Projectile(graphic, travel=(368, 48, 40, 0, 50, 0, 0),
                                  hit=Hit(Accuracy(Roll(0, 41)), style)))
            hit = player.combat.incoming_hits[-1]
            hit.land_tick = tick + 3
            if hit.damage > 0:
                self.manager.schedule(3, self._venom_on_arrival)
        return 3

    def _venom_on_arrival(self):
        if self.active():
            try_venom(self.player, self.manager._tick())

    def can_see(self, x, z):
        npc = self.npc
        return has_line_of_sight(self.server.npc_world.collision, npc.level,
                                 npc.cur_x, npc.cur_z, x, z, npc.size, npc.size)

    def aim_tail(self):
        player, npc = self.player, self.npc
        self.tail_target = (player.cur_x, player.cur_z)
        npc.face_tile(*self.tail_target)
        x, z = self.instance.region.to_source(*self.tail_target)
        boss_x, _ = self.instance.region.to_source(npc.cur_x, npc.cur_z)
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
        return 5

    def strike_tail(self, second=False):
        player = self.player
        x, z = player.cur_x, player.cur_z
        tx, tz = self.tail_target
        static_tile = self.instance.region.to_source(x, z)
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
        return 3 if second else 2

    def knock_back(self, x, z):
        target = x
        distance = 2 if self.tail_animation == 5806 else 1
        collision = self.server.npc_world.collision
        for _ in range(distance):
            if not has_line_of_walk(collision, self.npc.level, target, z, target + 1, z):
                break
            target += 1
        if target != x:
            exact_move(self.player, x, z, target, z, 0, 30, 512)
        self.player.player_info_state.set_sequence(1157)

    def damage(self, amount):
        self.player.combat.incoming_hits.append(
            IncomingHit(self.npc.index, amount, self.manager._tick(), HitType.TYPELESS)
        )

    def spit(self, kind, coords):
        npc = self.npc
        npc.anim_id = 5069
        _synth_sound(self.player, 790 if kind == "clouds" else 788)
        for index in range(0, len(coords), 2):
            sx, sz = coords[index:index + 2]
            x, z = self.instance.region.to_instance(sx, sz)
            cloud = kind == "clouds"
            start = 45 if cloud and index else 40
            end = 90 if cloud and index == 0 else 120
            travel = (368, 20, start, 10 if start == 45 else 0, end - start, 0, 0)
            npc.face_tile(x, z)
            _send_proj_anim(self.player, 1045 if cloud else 1047, travel, end,
                           0, npc.cur_x + npc.size // 2, npc.cur_z + npc.size // 2,
                           0, x - int(cloud), z - int(cloud), npc.level)
            if cloud:
                self.manager.schedule(end // 30, lambda x=x, z=z: self.cloud(x, z))
            else:
                self.manager.schedule(4, lambda x=x, z=z: self.snakeling(x, z))
        return 3

    def cloud(self, x, z):
        if not self.active():
            return
        key = (x, z)
        expires = self.manager._tick() + 30
        if key not in self.clouds:
            self.server.loc_world.place_loc(x - 1, z - 1, self.npc.level, CLOUD, 10, 0)
            self.manager.schedule(1, lambda: self.tick_cloud(key))
        self.clouds[key] = expires
        _synth_sound(self.player, 1930)

    def tick_cloud(self, key):
        if not self.active() or key not in self.clouds:
            return
        x, z = key
        if max(abs(self.player.cur_x - x), abs(self.player.cur_z - z)) <= 1:
            self.damage(randint(1, 4))
        if self.manager._tick() >= self.clouds[key]:
            del self.clouds[key]
            self.server.loc_world.remove_loc(x - 1, z - 1, self.npc.level, CLOUD, 10, 0)
            _synth_sound(self.player, 795 + randrange(2))
        else:
            self.manager.schedule(1, lambda: self.tick_cloud(key))

    def snakeling(self, x, z):
        if not self.active():
            return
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
                self.manager.remove_instance_npc(self.instance, npc)

        self.manager.schedule(67, expire)

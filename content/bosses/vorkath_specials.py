"""Timed mechanics for the Vorkath encounter."""

import random
from math import floor, hypot

from api.bosses.runtime.boss_fx import (
    npc_bounds_distance, send_npc_projectile, suppress_attacks,
)
from api.bosses.spec.damage_expr import Fixed
from api.bosses.spec.effect import Hit, Projectile
from api.combat.combat_commons import (
    HitType, IncomingHit, combat_effects, dragonfire_protection,
)
from api.combat.combat_scripts.combat_nvp import _npc_chase_step
from api.instances.instance_manager import get_instance_manager
from api.mechanics.toxins.player_poison import try_venom
from api.npc.combat_npc_defs import _ensure_npc_hp
from api.player_output.output import (
    _send_map_anim, _send_player_spotanim, _send_proj_anim,
)
from api.player_output.ui_api import mes
from content.skills.prayer.prayer_defs import VARBIT_QP_ACTIVE, VARP_PRAYER0
from engine.game.loc_world import _zone_queue
from engine.game.proj_types import proj_end_time, proj_hit_delay

ACID_POOL = 32000
ACID_POOL_SHAPE = 10
ZOMBIFIED_SPAWN = 8062
ACID_DURATION = 26
FREEZE_DURATION = 50
BREATH_TRAVEL = (120, 100, 27, 15, 40, 0, 5)
VENOM_TRAVEL = (120, 120, 27, 15, 40, 0, 5)
POOL_TRAVEL = (100, 0, 35, 40, 15, 64, 5)
BARRAGE_TRAVEL = (100, 100, 0, 15, 0, 0, 3)
SPAWN_TRAVEL = (240, 100, 35, 35, 85, 0, 0)
BOMB_TRAVEL = (160, 40, 35, 40, 80, 0, 5)


def _tile(player):
    return player.cur_x, player.cur_z


def vorkath_mouth_tile(npc, player, radius=3):
    """Find the launch tile toward the player."""
    centre_x = npc.cur_x + npc.size // 2
    centre_z = npc.cur_z + npc.size // 2
    dx = player.cur_x - centre_x
    dz = player.cur_z - centre_z
    distance = hypot(dx, dz)
    if distance == 0:
        return centre_x, centre_z
    return (
        floor(centre_x + radius * dx / distance + 0.5),
        floor(centre_z + radius * dz / distance + 0.5),
    )


def _ground_projectile(
    player, npc, spotanim, travel, tile, *, source_tile, end_time=None,
):
    src_x, src_z = source_tile
    if end_time is None:
        distance = max(abs(tile[0] - src_x), abs(tile[1] - src_z))
        end_time = proj_end_time(travel, distance)
    _send_proj_anim(player, spotanim, travel, end_time,
                    0, src_x, src_z, 0, *tile, npc.level)
    return proj_hit_delay(end_time)


def _hit(player, boss, damage, tick):
    # Controller callbacks already wait for the impact tick.
    player.combat.incoming_hits.append(
        IncomingHit(boss.index, damage, tick, HitType.TYPELESS))


class VorkathSpecial:
    def __init__(self, effect, manager, instance):
        self.player = effect.session
        self.boss = effect.npc
        self.encounter = effect.encounter
        self.tick = effect.tick
        self.manager = manager
        self.instance = instance
        self.server = self.manager._server

    def active(self):
        return (self.manager.session_for_player(self.player) is self.instance
                and self.manager.instance_for_npc(self.boss) == self.instance.id
                and self.player.hp > 0 and not self.boss.dead)

    def candidate_tiles(self):
        collision = self.server.npc_world.collision
        region = self.instance.region
        for x in range(2261, 2284):
            for z in range(4054, 4077):
                tile = region.to_instance(x, z)
                if (collision.get(*tile, self.boss.level) == 0
                        and npc_bounds_distance(self.boss, *tile) > 0):
                    yield tile

    def acid_barrage(self):
        self.boss.anim_id = 7957
        boss_centre = (
            self.boss.cur_x + self.boss.size // 2,
            self.boss.cur_z + self.boss.size // 2,
        )
        player_tile = _tile(self.player)
        candidates = [tile for tile in self.candidate_tiles()
                      if tile != player_tile]
        pools = set(random.sample(candidates, min(74, len(candidates))))
        if npc_bounds_distance(self.boss, *player_tile) > 0:
            pools.add(player_tile)
        for tile in pools:
            _ground_projectile(
                self.player, self.boss, 1483, POOL_TRAVEL, tile,
                source_tile=boss_centre, end_time=30 if tile == player_tile else 90,
            )

        suppress_attacks(self.boss, self.tick, 34)

        def start():
            if not self.active():
                return
            self.encounter.damage_scale = 0.5
            level = self.boss.level
            loc_world = self.server.loc_world
            for x, z in pools:
                loc_world._changes[(x, z, level, 2)] = {
                    "id": ACID_POOL, "shape": ACID_POOL_SHAPE, "angle": 0,
                }
                _zone_queue.queue_loc_add(
                    loc_id=ACID_POOL, x=x, z=z, level=level,
                    shape=ACID_POOL_SHAPE, angle=0)

            def step(elapsed, previous_tile=None):
                if not self.active() or elapsed >= ACID_DURATION:
                    self.encounter.damage_scale = 1.0
                    if self.manager.session_for_id(self.instance.id) is self.instance:
                        for x, z in pools:
                            loc_world._changes.pop((x, z, level, 2), None)
                            _zone_queue.queue_loc_del(
                                x=x, z=z, level=level,
                                shape=ACID_POOL_SHAPE, angle=0)
                    return
                tile = _tile(self.player)
                if previous_tile is not None:
                    _send_map_anim(self.player, 131, *previous_tile)
                    if tile == previous_tile:
                        _hit(self.player, self.boss, random.randint(30, 40), self._tick())
                if tile in pools:
                    damage = random.randint(1, 10)
                    _hit(self.player, self.boss, damage, self._tick())
                    if not getattr(self.player, "god_mode", False):
                        self.boss.hp = min(self.boss.max_hp, self.boss.hp + damage)
                if elapsed < ACID_DURATION - 1:
                    _ground_projectile(
                        self.player, self.boss, 1482, BARRAGE_TRAVEL, tile,
                        source_tile=boss_centre,
                    )
                self.manager.schedule(1, lambda: step(elapsed + 1, tile))

            step(0)

        self.manager.schedule(3, start)

    def ice_and_spawn(self):
        self.boss.anim_id = 7952
        end_time = send_npc_projectile(
            self.player, self.boss, 395, BREATH_TRAVEL,
            source_tile=vorkath_mouth_tile(self.boss, self.player),
        )
        suppress_attacks(self.boss, self.tick, FREEZE_DURATION + 10)

        def freeze_and_launch():
            if not self.active():
                return
            px, pz = _tile(self.player)
            candidates = [
                (x, z) for x, z in self.candidate_tiles()
                if 6 <= max(abs(x - px), abs(z - pz)) <= 9
            ]
            if not candidates:
                self.boss.action_delay = self._tick() + 3
                return
            tile = random.choice(candidates)
            self.boss.anim_id = 7960
            _send_player_spotanim(self.player, 369)
            combat = self.player.combat
            combat.frozen_until = 0
            combat_effects.clear_freeze_immunity(self.player)
            combat_effects.freeze(self.player, FREEZE_DURATION, self._tick())
            freeze_until = combat.frozen_until
            self.encounter.invulnerable = True

            def finish(add=None, explode=False):
                if add is not None:
                    self.manager.remove_instance_npc(self.instance, add)
                if combat.frozen_until == freeze_until:
                    combat_effects.unfreeze(self.player, self._tick())
                self.encounter.invulnerable = False
                if self.active():
                    if explode:
                        _send_map_anim(self.player, 163, add.cur_x, add.cur_z)
                        _hit(self.player, self.boss, round(add.hp * 1.579), self._tick())
                    self.boss.action_delay = self._tick() + 3

            def summon():
                if not self.active():
                    finish()
                    return
                add = self.manager.spawn_npc_raw(self.instance, ZOMBIFIED_SPAWN, *tile)
                if add is None:
                    finish()
                    return
                npc_world = self.server.npc_world
                _ensure_npc_hp(self.server.combat_system.npc_combat, add)
                # Drive this NPC's movement explicitly and suppress its
                # ordinary retaliation attacks throughout the special.
                add.drops_loot = False
                add.movement_locked = True
                add.target_index = self.player.player_index
                add.action_delay = freeze_until + 1

                def chase():
                    if add.dead:
                        # Let the NPC death animation finish and let the
                        # instance death listener detach the defeated add.
                        finish()
                        return
                    if not self.active() or npc_world.get(add.index) is not add:
                        finish(add)
                        return
                    if (npc_bounds_distance(add, *_tile(self.player)) <= 1
                            or self._tick() >= freeze_until):
                        finish(add, explode=True)
                        return
                    add.face_index = self.player.player_index
                    _npc_chase_step(self.server, self.player, add, self._tick())
                    self.manager.schedule(1, chase)

                self.manager.schedule(1, chase)

            delay = _ground_projectile(
                self.player, self.boss, 1484, SPAWN_TRAVEL, tile,
                source_tile=vorkath_mouth_tile(self.boss, self.player),
            )
            self.manager.schedule(delay, summon)

        self.manager.schedule(proj_hit_delay(end_time), freeze_and_launch)

    def _tick(self):
        return self.manager._tick()


def _instance_special(effect):
    manager = get_instance_manager()
    if manager is None:
        return
    instance = manager.session_for_player(effect.session)
    if (instance is None or instance.key != "vorkath"
            or manager.instance_for_npc(effect.npc) != instance.id):
        return
    return VorkathSpecial(effect, manager, instance)


def run_special(effect):
    special = _instance_special(effect)
    if special is None:
        return
    phase = effect.encounter.current_phase_name
    acid = phase == "acid_next" or (
        phase == "opening" and random.choice((False, True)))
    if acid:
        special.acid_barrage()
        effect.encounter.transition_to("ice_next", effect.tick)
    else:
        special.ice_and_spawn()
        effect.encounter.transition_to("acid_next", effect.tick)


def corrupt_prayer(player, tick):
    player.varps.set_varp(VARP_PRAYER0, 0)
    player.varps.set_varbit(VARBIT_QP_ACTIVE, 0)
    player.prayer_drain_counter = 0
    info = player.player_info_state
    if info.overhead_icon is not None and 0 <= info.overhead_icon <= 5:
        info.overhead_icon = None
        info.needs_appearance = True
    mes(player, "The dragonfire disables your prayers.")


def dragon_breath(
    effect, spotanim, impact, hit_sound, caps, on_land=None, *, travel=BREATH_TRAVEL,
):
    player = effect.session
    protection = dragonfire_protection
    # Four units per full protection tier: shield 3, antifire 2,
    # super antifire 4. Strong breath ignores Protect from Magic.
    tier = 3 if protection._wearing_any(
        player, protection.ANTIFIRE_SHIELDS | {8282, 11710}) else 0
    if player.varps.get_varbit(protection.VARBIT_SUPER_ANTIFIRE_POTION):
        tier += 4
    elif player.varps.get_varbit(protection.VARBIT_ANTIFIRE_POTION):
        tier += 2
    damage = random.randint(0, caps.get(tier, 0))
    effect.run(Projectile(
        spotanim=spotanim, travel=travel, impact=impact,
        hit_sound=hit_sound, hit=Hit(Fixed(damage), "typeless"),
        source_tile=vorkath_mouth_tile,
    ))
    if on_land is None:
        return
    special = _instance_special(effect)
    if special is None:
        return
    src_x, src_z = vorkath_mouth_tile(effect.npc, player)
    distance = max(abs(player.cur_x - src_x), abs(player.cur_z - src_z))
    delay = proj_hit_delay(proj_end_time(travel, distance))

    def land():
        if special.active():
            on_land(player, special._tick())

    special.manager.schedule(delay, land)


def dragonfire_bomb(effect):
    special = _instance_special(effect)
    if special is None:
        return

    player, boss = effect.session, effect.npc
    target_x, target_z = _tile(player)
    delay = _ground_projectile(
        player, boss, 1481, BOMB_TRAVEL, (target_x, target_z),
        source_tile=vorkath_mouth_tile(boss, player, radius=2),
    )
    suppress_attacks(boss, effect.tick, delay + 3)

    def land():
        if not special.active():
            return

        _send_map_anim(player, 157, target_x, target_z)
        if player.cur_level != boss.level:
            return
        distance = max(abs(player.cur_x - target_x), abs(player.cur_z - target_z))
        if distance == 0:
            _hit(player, boss, random.randint(110, 121), special._tick())
        elif distance == 1:
            _hit(player, boss, random.randint(50, 60), special._tick())

    special.manager.schedule(delay, land)


def envenom(player, tick):
    if random.randrange(2) == 0:
        try_venom(player, tick)




"""Timed mechanics for the Vorkath encounter."""

import random
from math import floor, hypot

from engine.game.npc_display import face_entity, show_sequence
from api.bosses.runtime.boss_fx import send_npc_projectile, suppress_attacks
from api.combat.combat_position import tile_distance
from api.combat.encounter_targeting import EncounterTargeting
from api.bosses.spec.damage_expr import Fixed
from api.bosses.spec.effect import Hit, Projectile
from api.combat.combat_commons import HitType, IncomingHit, combat_effects
from api.combat.combat_commons.dragonfire_protection import (
    ANTIFIRE_SHIELDS, antifire_level, wearing_any,
)
from api.combat.combat_scripts.combat_nvp import _npc_chase_step
from api.instances.instance_manager import get_instance_manager
from api.mechanics.toxins.player_poison import try_venom
from api.combat.combat_formulas.combat_formulas import hit_chance
from api.combat.combat_formulas.prayer_bonuses import VARBIT_PROTECT_MAGIC
from api.combat.combat_scripts.combat_nvp import npc_style_rolls
from engine.routefinder.line_validator import has_line_of_walk
from api.player_output.map_effects import spotanim_map
from api.player_output.output import (
    _send, _send_player_spotanim, _send_proj_anim, _synth_sound,
)
from api.player_output.ui_api import mes
from engine.game.proj_types import proj_end_time
from net.social_codecs import game_message

VORKATH_SHIELDS = ANTIFIRE_SHIELDS | {8282, 11710}
ACID_POOL = 32000
ACID_POOL_SHAPE = 10
ZOMBIFIED_SPAWN = 8063
FREEZE_DURATION = 100
BREATH_TRAVEL = (140, 124, 30, 14, 40, 128, 5)
POOL_TRAVEL = (340, 0, 32, 46, 58, 128, 0)
BARRAGE_TRAVEL = (140, 32, 0, 22, 30, 128, 0)
SPAWN_TRAVEL = (340, 0, 32, 46, 88, 128, 0)
BOMB_TRAVEL = (340, 36, 0, 46, 120, 128, 0)


def flight_ticks(cycles):
    return max(1, cycles // 30)


def _tile(player):
    return player.cur_x, player.cur_z


def vorkath_mouth_tile(npc, player, radius=2):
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


def _hit(player, boss, damage, tick):
    # Controller callbacks already wait for the impact tick.
    player.combat.incoming_hits.append(
        IncomingHit(boss, damage, tick, HitType.TYPELESS))


def end_special(area):
    cleanup = getattr(area, "end_special", None)
    if cleanup:
        area.end_special = None
        cleanup()


class VorkathSpecial:
    def __init__(self, effect, manager, instance):
        self.player = effect.session
        self.boss = effect.npc
        self.boss_life = self.boss.life_id
        self.encounter = effect.encounter
        self.tick = effect.tick
        self.manager = manager
        self.instance = instance
        self.server = self.manager._server

    def active(self):
        return (self.player.logged_in and self.player.hp > 0
                and self.manager.session_for_player(self.player) is self.instance
                and self.instance.spec.boundary(*_tile(self.player), self.player.cur_level)
                and self.boss.life_id == self.boss_life
                and self.manager.npcs.is_live(self.instance, self.boss))

    def candidate_tiles(self):
        collision = self.instance.loc_world.collision
        for x in range(2261, 2284):
            for z in range(4054, 4077):
                tile = x, z
                if (collision.get_static(*tile, self.boss.level) == 0
                        and tile_distance(self.boss, *tile) > 0):
                    yield tile

    def acid_tiles(self):
        available = set(self.candidate_tiles())
        pools = []
        for cx in range(7):
            for cz in range(7):
                if cx == cz == 3:
                    continue
                cell = [(2262 + 3 * cx + dx, 4055 + 3 * cz + dz)
                        for dx in range(3) for dz in range(3)]
                choices = [tile for tile in cell if tile in available]
                if choices:
                    pools.append(random.choice(choices))
        for z in (4054, 4076):
            for offset in (4, 14):
                pools.append((2262 + offset + random.randrange(3), z))
        for x in (2261, 2283):
            for offset in (4, 14):
                pools.append((x, 4055 + offset + random.randrange(3)))
        pools.append(_tile(self.player))
        return [tile for tile in dict.fromkeys(pools) if tile in available]

    def acid_barrage(self):
        show_sequence(self.boss, 7957)
        self.encounter.damage_scale = 0.5
        pools = self.acid_tiles()
        mouth = vorkath_mouth_tile(self.boss, self.player)
        for tile in pools:
            _ground_projectile(self.player, self.boss, 1483, POOL_TRAVEL, tile,
                               source_tile=mouth, end_time=90)
        suppress_attacks(self.boss, self.tick, 33)
        placements = {}

        def clear():
            self.encounter.damage_scale = 1.0
            for pool in placements.values():
                pool.remove()
            placements.clear()

        def impact(tile, leech):
            if not self.active():
                return
            if leech:
                self.boss.hp = min(self.boss.max_hp, self.boss.hp + leech)
            if tile:
                spotanim_map(self.player, 131, *tile, height=30)
                if _tile(self.player) == tile:
                    _hit(self.player, self.boss, random.randint(25, 41), self._tick())

        def step(shot=0):
            if self.instance.end_special is not clear:
                return
            if not self.active():
                end_special(self.instance)
                return
            if not shot:
                for tile in pools:
                    placements[tile] = self.instance.loc_world.place_loc(
                        *tile, self.boss.level, ACID_POOL, ACID_POOL_SHAPE, random.randrange(4))
                _synth_sound(self.player, 3308)
            tile = _tile(self.player)
            if shot:
                _ground_projectile(self.player, self.boss, 1482, BARRAGE_TRAVEL, tile,
                                   source_tile=vorkath_mouth_tile(self.boss, self.player), end_time=30)
            if shot == 25:
                end_special(self.instance)
            pool = placements.get(tile)
            leech = 0
            if pool is not None and pool.active:
                damage = random.randint(1, 10)
                _hit(self.player, self.boss, damage, self._tick())
                if not getattr(self.player, "god_mode", False):
                    leech = damage
            if shot or leech:
                self.manager.schedule(1, lambda: impact(tile if shot else None, leech), session=self.instance)
            if shot < 25:
                self.manager.schedule(1, lambda: step(shot + 1), session=self.instance)

        self.instance.end_special = clear
        self.manager.schedule(3, step, session=self.instance)

    def spawn_tile(self):
        px, pz = _tile(self.player)
        tiles = list(self.candidate_tiles())
        for distance in (8, 7, 9, 6, 10):
            choices = [(x, z) for x, z in tiles
                       if max(abs(x - px), abs(z - pz)) == distance
                       and has_line_of_walk(self.instance.loc_world.collision, self.boss.level,
                                           x, z, px, pz)]
            if choices:
                return random.choice(choices)

    def ice_and_spawn(self):
        show_sequence(self.boss, 7952)
        end_time = send_npc_projectile(
            self.player, self.boss, 395, BREATH_TRAVEL,
            source_tile=vorkath_mouth_tile(self.boss, self.player))
        suppress_attacks(self.boss, self.tick, FREEZE_DURATION + 10)
        self.encounter.invulnerable = True
        combat = self.player.combat
        frozen_until = add = life = None

        def release():
            if frozen_until and combat.frozen_until == frozen_until:
                combat_effects.unfreeze(self.player, self._tick())
                combat_effects.clear_freeze_immunity(self.player)

        def immune(attacker, target, tick):
            if target is self.boss:
                mes(attacker, "The dragon is currently immune to your attacks.")

        self.instance.on_attack = immune

        def finish():
            if self.instance.on_attack is immune:
                self.instance.on_attack = None
            if add is not None and add.life_id == life:
                self.manager.npcs.remove(self.instance, add)
            release()
            self.encounter.invulnerable = False
            if self.active():
                self.boss.action_delay = self._tick() + 1

        def valid():
            if self.instance.end_special is not finish:
                return False
            if not self.active() or (add is not None and (
                    add.life_id != life or not self.manager.npcs.is_live(self.instance, add))):
                end_special(self.instance)
                return False
            return True

        def chase(born):
            if not valid():
                return
            if tile_distance(add, *_tile(self.player)) <= 1 or self._tick() - born > 60:
                show_sequence(add, 7890)
                spotanim_map(self.player, 1460, *_tile(add), height=30, delay=22)
                damage = min(38, max(0, add.hp)) * 60 // 38
                release()
                mes(self.player, "<col=ff3045>The spawn violently explodes, unfreezing you as it does so.</col>")

                def explode():
                    if valid():
                        _hit(self.player, self.boss, damage, self._tick())
                        end_special(self.instance)

                self.manager.schedule(1, explode, session=self.instance)
                return
            face_entity(add, self.player.player_index)
            _npc_chase_step(self.server, self.player, add, self._tick())
            self.manager.schedule(1, lambda: chase(born), session=self.instance)

        def summon(tile):
            nonlocal add, life
            if not valid():
                return
            add = self.manager.npcs.spawn_at(self.instance, ZOMBIFIED_SPAWN, *tile, movement_locked=True)
            if add is None:
                end_special(self.instance)
                return
            life = add.life_id
            add.max_hp = add.hp = 38
            add.walk_through_entities = True
            add.drops_loot = False
            add.targeting = EncounterTargeting()
            face_entity(add, self.player.player_index)
            born = self._tick()
            self.manager.schedule(1, lambda: chase(born), session=self.instance)

        def freeze_and_launch():
            nonlocal frozen_until
            if not valid():
                return
            tile = self.spawn_tile()
            if tile is None:
                end_special(self.instance)
                return
            show_sequence(self.boss, 7960)
            _send_player_spotanim(self.player, 369)
            combat.frozen_until = 0
            combat_effects.clear_freeze_immunity(self.player)
            combat_effects.freeze(self.player, FREEZE_DURATION, self._tick())
            frozen_until = combat.frozen_until
            _ground_projectile(self.player, self.boss, 1484, SPAWN_TRAVEL, tile,
                               source_tile=vorkath_mouth_tile(self.boss, self.player), end_time=120)
            self.manager.schedule(4, lambda: summon(tile), session=self.instance)

        self.instance.end_special = finish
        self.manager.schedule(flight_ticks(end_time), freeze_and_launch, session=self.instance)

    def _tick(self):
        return self.manager._tick()


def _instance_special(effect):
    manager = get_instance_manager()
    if manager is None:
        return
    instance = manager.session_for_player(effect.session)
    if (instance is None or instance.key != "vorkath"
            or not manager.npcs.is_live(instance, effect.npc)):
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
    combat_effects.replace_active_prayers(player)
    mes(player, "<col=ff3045>Your prayers have been disabled!</col>")


def dragon_breath(effect, spotanim, impact, hit_sound, on_land=None):
    player = effect.session
    attack, defence, _ = npc_style_rolls(effect.equipment, player, effect.npc, effect.defs, HitType.MAGIC)
    accurate = random.random() < hit_chance(attack, defence)
    shield = wearing_any(player, VORKATH_SHIELDS)
    prayer = player.varps.get_varbit(VARBIT_PROTECT_MAGIC)
    potion = antifire_level(player)
    if shield:
        cap = 20
    elif prayer:
        cap = 30
    else:
        cap = 80 if accurate else 50
    # Combat.Vorkath sends dragonfire, venom or prayer. None uses the "normal" exemption.
    damage = max(0, random.randint(0, cap) - 10 * potion - 5)
    effect.run(Projectile(
        spotanim=spotanim, travel=BREATH_TRAVEL, impact=impact,
        hit_sound=hit_sound, hit=Hit(Fixed(damage), "typeless"),
        source_tile=vorkath_mouth_tile, hit_delay=flight_ticks,
    ))
    special = _instance_special(effect)
    if special is None:
        return
    src_x, src_z = vorkath_mouth_tile(effect.npc, player)
    distance = max(abs(player.cur_x - src_x), abs(player.cur_z - src_z))
    delay = flight_ticks(proj_end_time(BREATH_TRAVEL, distance))

    def land():
        if not special.active():
            return
        name = {1470: "venomous", 1471: "corrupting"}.get(spotanim, "fiery")
        breath_messages(player, name, shield, prayer, potion)
        if on_land is not None:
            on_land(player, special._tick())

    special.manager.schedule(delay, land, session=special.instance)


def breath_messages(player, name, shield, prayer, potion):
    # Protection lines use the filtered game channel. The burn warning is unfiltered.
    def protection(line):
        _send(player, *game_message(line, msg_type=105), "MESSAGE_GAME")

    if prayer:
        protection(f"Your prayers resist some of the dragon's {name} breath!")
    if shield:
        protection(f"Your shield absorbs most of the dragon's {name} breath!")
    if not (shield or prayer):
        mes(player, f"You're horribly burnt by the dragon's {name} breath!")
    if potion == 2:
        protection(f"Your super antifire potion helps to protect you from the dragon's {name} breath!")
    elif potion == 1:
        protection("Your antifire potion helps to protect you from the dragon's breath!")


def dragonfire_bomb(effect):
    special = _instance_special(effect)
    if special is None:
        return
    player, boss = effect.session, effect.npc

    def launch():
        if not special.active():
            return
        x, z = _tile(player)
        _ground_projectile(player, boss, 1481, BOMB_TRAVEL, (x, z),
                           source_tile=vorkath_mouth_tile(boss, player), end_time=120)

        def land():
            if not special.active():
                return
            spotanim_map(player, 1466, x, z, height=38)
            roll = random.randint(80, 120)
            for viewer in special.instance.players.values():
                distance = max(abs(viewer.cur_x - x), abs(viewer.cur_z - z))
                if viewer.cur_level == boss.level and distance <= 1 and viewer.hp > 0:
                    _hit(viewer, boss, roll if distance == 0 else roll // 2, special._tick())

        special.manager.schedule(4, land, session=special.instance)

    special.manager.schedule(1, launch, session=special.instance)


def envenom(player, tick):
    if random.randrange(2) == 0:
        try_venom(player, tick)

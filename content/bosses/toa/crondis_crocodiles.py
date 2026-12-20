from dataclasses import dataclass, field
from random import choice, randint

from api.bosses.dsl.boss_dsl import ability
from api.bosses.runtime.boss_fx import suppress_attacks
from api.bosses.spec.damage_expr import Accuracy, Custom
from api.bosses.spec.effect import Hit, Sound
from api.combat.combat_commons.combat_effects import stat_drain
from api.combat.combat_commons.types import HitImpact
from api.combat.combat_formulas.prayer_bonuses import VARBIT_PROTECT_MELEE
from api.stats.stats import STAT_PRAYER
from api.combat.combat_position import edge_distance
from api.combat.npc_targeting import EncounterTargeting
from api.npc.approach import NpcApproach
from content.bosses.toa import crondis_container
from content.bosses.toa.toa_mechanics import challenge_targets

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
AGGRO_RANGE = 3
ATTACK_RATE = 7
ATTACK_ANIM = 9804
ATTACK_SOUND = 386


def _bite_landed(player, tick):
    if player.varps.get_varbit(VARBIT_PROTECT_MELEE):
        stat_drain(player, (STAT_PRAYER,), 12)
    crondis_container.bite(player)


def bite_attack(hazards):
    impact = HitImpact(penetration=100, on_hit=_bite_landed)

    def roll(npc, player, tick):
        damage = min(36, 18 + 3 * hazards.recent_hits(player, tick))
        if player.varps.get_varbit(VARBIT_PROTECT_MELEE):
            damage //= 3
        return min(player.hp, damage)

    return ability(anim=ATTACK_ANIM, sound=Sound(ATTACK_SOUND),
                   hit=Hit(Accuracy(Custom(roll)), "melee", delay=1, impact=impact))


@dataclass
class Crocodile:
    wake_at: int
    approach: NpcApproach = field(default_factory=NpcApproach)


class CrondisCrocodiles:
    def __init__(self, instance, manager, locs, engage_npc, hazards):
        self.bite = bite_attack(hazards)
        self.engage_npc = engage_npc
        self.elapsed = 0
        self.instance = instance
        self.manager = manager
        self.npcs = manager.npcs
        self.locs = locs
        self.room = instance.toa_raid.room_states["crondis"]
        self.spawns, walls = choice(SIDES)
        for x, z, angle in walls:
            locs.place_loc(*instance.region.to_instance(x, z), 0, WALL, 10, angle)
        self.next_wave = randint(46, 50)
        self.actors = {}

    def clear(self):
        for croc in self.npcs.members(self.instance.id, lives=self.actors):
            self.npcs.remove(self.instance, croc)
        self.actors.clear()
        self.elapsed = 0

    def reset(self):
        self.clear()
        self.next_wave = randint(46, 50) - RESET_SOONER

    def forget(self, npc):
        self.actors.pop(npc.life_id, None)

    def _candidates(self, npc):
        actor = self.actors.get(npc.life_id)
        if (actor is None or self.elapsed < actor.wake_at
                or self.instance.toa_raid.current_room != "crondis"):
            return ()
        return challenge_targets(self.manager, self.instance)

    @staticmethod
    def _carrying_water(npc, player):
        return (edge_distance(player, npc) <= AGGRO_RANGE
                and crondis_container.water(player, crondis_container.held_slot(player)) > 0)

    def _retaliate(self, npc, player):
        palm = self.instance.toa_raid.game_state["crondis"]["palm"]
        return not (palm.water and palm.npc is not None) and crondis_container.held_slot(player) is None

    def _spawn_wave(self, elapsed, palm):
        size = self.room.team_size
        tiles = self.spawns[:(size + 1) // 2]
        wave = self.npcs.spawn_group(self.instance, ((CROCODILE, *tile) for tile in tiles))
        for croc in wave or ():
            croc.max_hp = croc.max_hp or 30
            croc.hp = croc.max_hp
            if palm is not None:
                croc.face_tile(palm.cur_x + palm.size // 2, palm.cur_z + palm.size // 2)
            self.actors[croc.life_id] = Crocodile(elapsed + WAKE_TICKS)
            croc.attack_effect = self.bite
            croc.targeting = EncounterTargeting(
                self._candidates, priority=self._carrying_water, retaliate=self._retaliate,
            )

    def tick(self, palm, elapsed):
        self.elapsed = elapsed
        members = self.npcs.members(self.instance.id, lives=self.actors)
        self.actors = {npc.life_id: self.actors[npc.life_id] for npc in members}
        if elapsed >= self.next_wave:
            self.next_wave = elapsed + randint(46, 50)
            if len(members) < MAX_ALIVE:
                self._spawn_wave(elapsed, palm.npc)

        for croc in members:
            actor = self.actors[croc.life_id]
            if croc.dead or croc.hp <= 0 or elapsed < actor.wake_at:
                continue
            fighting = croc.targeting.update(croc, self.engage_npc)
            target = palm.npc if palm.water and not fighting else None
            if not actor.approach.crawl_to(croc, target):
                continue
            tick = self.manager._tick()
            if tick < croc.action_delay:
                continue
            suppress_attacks(croc, tick, ATTACK_RATE)
            croc.anim_id = ATTACK_ANIM
            self.locs.play_loc_sound(croc.cur_x, croc.cur_z, croc.level, ATTACK_SOUND,
                                     self.manager._players_in(self.instance), radius=4)
            palm.drain(randint(2, 5))

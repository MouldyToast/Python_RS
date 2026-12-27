"""Combat abilities for the awake forms of Vorkath."""

from functools import partial

from api.bosses.dsl.boss_dsl import (
    ability, boss, force_every_attacks, phase, weighted,
)
from api.bosses.spec.condition import WithinMeleeRange
from api.bosses.spec.damage_expr import Custom, Fixed, Min
from api.bosses.runtime.effect_interpreter import NpcRoll
from api.bosses.spec.effect import Hit, Projectile, Scripted, Sound
from .mechanics import (
    BREATH_TRAVEL, flight_ticks, corrupt_prayer, dragon_breath, dragonfire_bomb,
    envenom, run_special,
    vorkath_mouth_tile,
)

npc_ids = [8060, 8061]

def ranged_cap(npc, player, tick):
    return 28 if npc.type_id == 8060 else 32


combat_phase = phase(
    selector=weighted(
        ("melee", 19, WithinMeleeRange),
        ("ranged", 30),
        ("magic", 24),
        ("dragonfire", 15),
        ("toxic_breath", 11),
        ("dragonfire_bomb", 11),
        ("prayer_breath", 8),
    ),
    force_abilities=(force_every_attacks(6, 6, "special"),),
)

spec = boss(
    "npc.8060", "npc.8061",
    stats={"attack_rate": 5},
    abilities={
        "melee": ability(
            anim=7951, sound=Sound(1521), hit=Hit(Min(NpcRoll(), Fixed(32)), "melee", immediate=True),
        ),
        "magic": ability(
            anim=7952, sound=Sound(408),
            projectile=Projectile(
                spotanim=1479, travel=BREATH_TRAVEL,
                impact=1480, hit_sound=223, hit=Hit(Min(NpcRoll(), Fixed(30)), "magic"),
                source_tile=vorkath_mouth_tile, hit_delay=flight_ticks,
            ),
        ),
        "ranged": ability(
            anim=7952, sound=Sound(408),
            projectile=Projectile(
                spotanim=1477, travel=BREATH_TRAVEL,
                impact=1478, hit_sound=3403, hit=Hit(Min(NpcRoll(), Custom(ranged_cap)), "ranged"),
                source_tile=vorkath_mouth_tile, hit_delay=flight_ticks,
            ),
        ),
        "dragonfire": ability(
            Scripted(partial(dragon_breath, spotanim=393, impact=1466,
                             hit_sound=156)),
            anim=7952, sound=Sound(585),
        ),
        "prayer_breath": ability(
            Scripted(partial(dragon_breath, spotanim=1471, impact=1473,
                             hit_sound=135,
                             on_land=corrupt_prayer)),
            anim=7952, sound=Sound(284),
        ),
        "toxic_breath": ability(
            Scripted(partial(dragon_breath, spotanim=1470, impact=1472,
                             hit_sound=129,
                             on_land=envenom)),
            anim=7952, sound=Sound(587),
        ),
        "dragonfire_bomb": ability(
            Scripted(dragonfire_bomb),
            anim=7960, sound=Sound(1519),
        ),
        "special": Scripted(run_special),
    },
    phases={
        "opening": combat_phase,
        "acid_next": combat_phase,
        "ice_next": combat_phase,
    },
)

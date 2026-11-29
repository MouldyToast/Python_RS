"""Combat abilities for the awake, post-quest Vorkath."""

from functools import partial

from api.bosses.dsl.boss_dsl import (
    ability, boss, force_every_attacks, phase, weighted,
)
from api.bosses.spec.condition import WithinMeleeRange
from api.bosses.spec.damage_expr import Roll
from api.bosses.spec.effect import Hit, Projectile, Scripted, Sound
from content.bosses.vorkath_specials import (
    BREATH_TRAVEL, VENOM_TRAVEL, corrupt_prayer, dragon_breath, dragonfire_bomb,
    envenom, run_special,
    vorkath_mouth_tile,
)

npc_ids = [8061]

REGULAR_BREATH_CAPS = {0: 70, 2: 40, 3: 20, 4: 15, 5: 10, 6: 5}
SPECIAL_BREATH_CAPS = {0: 72, 2: 35, 3: 15, 4: 10}

combat_phase = phase(
    selector=weighted(
        ("melee", 1, WithinMeleeRange),
        ("magic", 1),
        ("ranged", 1),
        ("dragonfire", 2),
        ("prayer_breath", 1),
        ("toxic_breath", 1),
        ("dragonfire_bomb", 1),
    ),
    force_abilities=(force_every_attacks(6, 6, "special"),),
)

spec = boss(
    "npc.8061",
    stats={"attack_rate": 5},
    abilities={
        "melee": ability(
            anim=7951, sound=Sound(1521), hit=Hit(Roll(0, 32), "melee"),
        ),
        "magic": ability(
            anim=7952, sound=Sound(408),
            projectile=Projectile(
                spotanim=1479, travel=BREATH_TRAVEL,
                impact=1480, hit_sound=223, hit=Hit(Roll(0, 30), "magic"),
                source_tile=vorkath_mouth_tile,
            ),
        ),
        "ranged": ability(
            anim=7952, sound=Sound(408),
            projectile=Projectile(
                spotanim=1477, travel=BREATH_TRAVEL,
                impact=1478, hit_sound=3403, hit=Hit(Roll(0, 32), "ranged"),
                source_tile=vorkath_mouth_tile,
            ),
        ),
        "dragonfire": ability(
            Scripted(partial(dragon_breath, spotanim=393, impact=157,
                             hit_sound=156, caps=REGULAR_BREATH_CAPS)),
            anim=7952, sound=Sound(585),
        ),
        "prayer_breath": ability(
            Scripted(partial(dragon_breath, spotanim=1471, impact=1473,
                             hit_sound=135, caps=SPECIAL_BREATH_CAPS,
                             on_land=corrupt_prayer)),
            anim=7952, sound=Sound(284),
        ),
        "toxic_breath": ability(
            Scripted(partial(dragon_breath, spotanim=1470, impact=1472,
                             hit_sound=129, caps=SPECIAL_BREATH_CAPS,
                             on_land=envenom, travel=VENOM_TRAVEL)),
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




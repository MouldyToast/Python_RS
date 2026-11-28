# api/bosses/dsl/dragon_dsl.py — port of OpenRune api/bosses/dsl/DragonDsl.kt
# + DragonDslHigh.kt (verified against 2026-07-14 shallow clone)
"""Dragon-family spec templates: dragon(), wyvern(), adamant_dragon(),
rune_dragon(), mithril_dragon(). Every anim/spotanim/projanim name, damage
roll, weight, and requires-condition is copied verbatim from the Kotlin.

These are the sitting-5 template targets for the generator's dragon /
dragon_metal / wyvern tiers; nothing consumes them this sitting.
"""

from __future__ import annotations

from api.bosses.dsl.boss_dsl import ability, boss, phase, weighted
from api.bosses.spec.boss_spec import BossSpec
from api.bosses.spec.condition import WithinMeleeRange
from api.bosses.spec.damage_expr import Roll
from api.bosses.spec.effect import Freeze, Hit, HitType, Poison, Projectile, Spotanim

_DRAGON_BREATH_ANIM = "seq.dragon_firebreath_all_attack"
_DRAGON_MELEE_ANIM = "seq.dragon_attack"


def dragon(
    npc_type: str,
    melee_max: int,
    dragonfire_max: int = 50,
    ranged: bool = False,
    metal: bool = False,
    freeze_ticks: int = 0,
    attack_rate: int = 4,
) -> BossSpec:
    """Kotlin: dragon(npcType, meleeMax, dragonfireMax=50, ranged=false,
    metal=false, freezeTicks=0, attackRate=4)."""
    is_ranged = ranged or metal
    fire_type = HitType.DRAGONFIRE_METAL if metal else HitType.DRAGONFIRE
    freeze = Freeze(freeze_ticks, chance=1, out_of=3) if freeze_ticks > 0 else None

    melee = ability(
        anim=_DRAGON_MELEE_ANIM,
        hit=Hit(Roll(0, melee_max), HitType.MELEE),
    )
    if is_ranged:
        fire = ability(
            anim=_DRAGON_BREATH_ANIM,
            projectile=Projectile(
                spotanim="spotanim.dragon_ranged_fire_attack",
                travel="projanim.dragonfire",
                hit=Hit(Roll(0, dragonfire_max), fire_type),
            ),
            freeze=freeze,
        )
        selector = weighted(
            ("melee", 3, WithinMeleeRange),
            ("dragonfire", 2),
        )
    else:
        fire = ability(
            anim=_DRAGON_BREATH_ANIM,
            spotanim=Spotanim("spotanim.firebreath_attack", height=100),
            hit=Hit(Roll(0, dragonfire_max), fire_type),
            freeze=freeze,
        )
        selector = weighted(
            ("melee", 5, WithinMeleeRange),
            ("dragonfire", 1, WithinMeleeRange),
        )
    return boss(
        npc_type,
        stats=dict(attack_rate=attack_rate, aggression_radius=8),
        abilities={"melee": melee, "dragonfire": fire},
        phases={"combat": phase(selector=selector)},
    )


def wyvern(
    npc_type: str,
    melee_max: int,
    ice_max: int = 50,
    freeze_ticks: int = 11,
    attack_rate: int = 4,
) -> BossSpec:
    """Kotlin: wyvern(npcType, meleeMax, iceMax=50, freezeTicks=11,
    attackRate=4)."""
    melee = ability(
        anim=_DRAGON_MELEE_ANIM,
        hit=Hit(Roll(0, melee_max), HitType.MELEE),
    )
    ice = ability(
        anim="seq.wyvern_skeleton_iceball",
        projectile=Projectile(
            spotanim="spotanim.wyvern_skeleton_travel_iceball",
            launch="spotanim.wyvern_skeleton_launch_iceball",
            travel="projanim.dragonfire",
            hit=Hit(Roll(0, ice_max), HitType.WYVERN_ICE),
        ),
        freeze=Freeze(freeze_ticks, chance=1, out_of=3),
    )
    return boss(
        npc_type,
        stats=dict(attack_rate=attack_rate, aggression_radius=8),
        abilities={"melee": melee, "ice_breath": ice},
        phases={
            "combat": phase(
                selector=weighted(
                    ("melee", 3, WithinMeleeRange),
                    ("ice_breath", 2),
                )
            )
        },
    )


def adamant_dragon(npc_type: str) -> BossSpec:
    """Kotlin: adamantDragon(npcType) — DragonDslHigh.kt."""
    melee = ability(
        anim=_DRAGON_MELEE_ANIM,
        hit=Hit(Roll(0, 29), HitType.MELEE),
    )
    melee_fire = ability(
        anim=_DRAGON_BREATH_ANIM,
        spotanim=Spotanim("spotanim.firebreath_attack", height=100),
        hit=Hit(Roll(0, 50), HitType.DRAGONFIRE_METAL),
    )
    ranged_fire = ability(
        anim=_DRAGON_BREATH_ANIM,
        projectile=Projectile(
            spotanim="spotanim.dragon_ranged_fire_attack",
            travel="projanim.dragonfire",
            hit=Hit(Roll(0, 50), HitType.DRAGONFIRE_METAL),
        ),
    )
    magic = ability(
        anim=_DRAGON_BREATH_ANIM,
        projectile=Projectile(
            spotanim="spotanim.earthwave_travel",
            travel="projanim.magic_spell",
            hit=Hit(Roll(0, 20), HitType.MAGIC),
        ),
    )
    ranged = ability(
        anim=_DRAGON_BREATH_ANIM,
        projectile=Projectile(
            spotanim="spotanim.golem_ranged_travel",
            travel="projanim.bolt",
            hit=Hit(Roll(0, 20), HitType.RANGED),
        ),
    )
    poison = ability(
        anim=_DRAGON_BREATH_ANIM,
        projectile=Projectile(
            spotanim="spotanim.adamant_dragon_poisonball",
            travel="projanim.dragonfire",
            hit=Hit(Roll(0, 25), HitType.TYPELESS),
        ),
        poison=Poison(damage=8, chance=1, out_of=1),
    )
    return boss(
        npc_type,
        stats=dict(attack_rate=4, aggression_radius=8),
        abilities={
            "melee": melee,
            "melee_dragonfire": melee_fire,
            "ranged_dragonfire": ranged_fire,
            "magic": magic,
            "ranged": ranged,
            "poison": poison,
        },
        phases={
            "combat": phase(
                selector=weighted(
                    ("melee", 4, WithinMeleeRange),
                    ("melee_dragonfire", 2, WithinMeleeRange),
                    ("ranged_dragonfire", 3),
                    ("magic", 3),
                    ("ranged", 3),
                    ("poison", 2),
                )
            )
        },
    )


def rune_dragon(npc_type: str) -> BossSpec:
    """Kotlin: runeDragon(npcType) — DragonDslHigh.kt."""
    melee = ability(
        anim=_DRAGON_MELEE_ANIM,
        hit=Hit(Roll(0, 29), HitType.MELEE),
    )
    melee_fire = ability(
        anim=_DRAGON_BREATH_ANIM,
        spotanim=Spotanim("spotanim.firebreath_attack", height=100),
        hit=Hit(Roll(0, 50), HitType.DRAGONFIRE_METAL),
    )
    ranged_fire = ability(
        anim=_DRAGON_BREATH_ANIM,
        projectile=Projectile(
            spotanim="spotanim.dragon_ranged_fire_attack",
            travel="projanim.dragonfire",
            hit=Hit(Roll(0, 50), HitType.DRAGONFIRE_METAL),
        ),
    )
    magic = ability(
        anim=_DRAGON_BREATH_ANIM,
        projectile=Projectile(
            spotanim="spotanim.waterwave_travel",
            travel="projanim.magic_spell",
            hit=Hit(Roll(0, 26), HitType.MAGIC),
        ),
    )
    ranged = ability(
        anim=_DRAGON_BREATH_ANIM,
        projectile=Projectile(
            spotanim="spotanim.golem_ranged_travel",
            travel="projanim.bolt",
            hit=Hit(Roll(0, 31), HitType.RANGED),
        ),
    )
    spark = ability(
        anim=_DRAGON_BREATH_ANIM,
        projectile=Projectile(
            spotanim="spotanim.rune_dragon_electovortex",
            travel="projanim.magic_spell",
            hit=Hit(Roll(0, 40), HitType.MAGIC),
        ),
    )
    return boss(
        npc_type,
        stats=dict(attack_rate=4, aggression_radius=8),
        abilities={
            "melee": melee,
            "melee_dragonfire": melee_fire,
            "ranged_dragonfire": ranged_fire,
            "magic": magic,
            "ranged": ranged,
            "spark": spark,
        },
        phases={
            "combat": phase(
                selector=weighted(
                    ("melee", 4, WithinMeleeRange),
                    ("melee_dragonfire", 2, WithinMeleeRange),
                    ("ranged_dragonfire", 3),
                    ("magic", 3),
                    ("ranged", 3),
                    ("spark", 2),
                )
            )
        },
    )


def mithril_dragon(npc_type: str) -> BossSpec:
    """Kotlin: mithrilDragon(npcType) — DragonDslHigh.kt."""
    melee = ability(
        anim=_DRAGON_MELEE_ANIM,
        hit=Hit(Roll(0, 28), HitType.MELEE),
    )
    melee_fire = ability(
        anim=_DRAGON_BREATH_ANIM,
        spotanim=Spotanim("spotanim.firebreath_attack", height=100),
        hit=Hit(Roll(0, 50), HitType.DRAGONFIRE_METAL),
    )
    ranged_fire = ability(
        anim=_DRAGON_BREATH_ANIM,
        projectile=Projectile(
            spotanim="spotanim.dragon_ranged_fire_attack",
            travel="projanim.dragonfire",
            hit=Hit(Roll(0, 50), HitType.DRAGONFIRE_METAL),
        ),
    )
    magic = ability(
        anim="seq.brut_dragon_casting",
        projectile=Projectile(
            spotanim="spotanim.waterblast_travel",
            travel="projanim.magic_spell",
            hit=Hit(Roll(0, 18), HitType.MAGIC),
        ),
    )
    magical_ranged = ability(
        anim="seq.brut_dragon_casting",
        projectile=Projectile(
            spotanim="spotanim.ice_arrow_travel",
            travel="projanim.magic_spell",
            hit=Hit(Roll(0, 18), HitType.MAGIC),
        ),
    )
    return boss(
        npc_type,
        stats=dict(attack_rate=4, aggression_radius=8),
        abilities={
            "melee": melee,
            "melee_dragonfire": melee_fire,
            "ranged_dragonfire": ranged_fire,
            "magic": magic,
            "magical_ranged": magical_ranged,
        },
        phases={
            "combat": phase(
                selector=weighted(
                    ("melee", 4, WithinMeleeRange),
                    ("melee_dragonfire", 2, WithinMeleeRange),
                    ("ranged_dragonfire", 3),
                    ("magic", 3),
                    ("magical_ranged", 3),
                )
            )
        },
    )

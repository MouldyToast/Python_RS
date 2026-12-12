# content/bosses/kbd/spec.py — port of OpenRune
# content/bosses/kbd/KingBlackDragon.kt (verified against 2026-07-14
# shallow clone; sitting 6). Every value verbatim from the Kotlin.
#
# RSCM names verified at rev 239: npc.king_dragon=239 (npc.sym),
# seq.dragon_attack=80, seq.dragon_firebreath_all_attack=81 (seq.sym),
# spotanim.dragon_ranged_fire_attack=393, _toxic_=394, _ice_=395,
# _lightning_=396 (spotanim.sym), stat.attack/strength/defence/
# ranged/magic = 0/2/1/4/6 (stat.sym), projanim.dragonfire =
# boss_fx registry id 16.
#
# Layer-1 data (stats/attributes/weakness) stays in the generated
# content/npcs boss stub — this file carries behavior only. All four
# breaths are HitType DRAGONFIRE per the Kotlin (the chromatic type:
# protect-from-magic and antifire cap every breath, OpenRune-inherited
# behavior).
#
# KingBlackDragonInstance.kt is Scurrius-class instancing — deferred.

"""King Black Dragon — hand-written boss spec (sitting 6)."""

from api.bosses.dsl.boss_dsl import ability, boss, phase, weighted
from api.bosses.dsl.stat_drain_builder import StatDrainBuilder
from api.bosses.spec.condition import WithinMeleeRange
from api.bosses.spec.damage_expr import Roll
from api.bosses.spec.effect import Freeze, Hit, Poison, Projectile
from api.bosses.spec.odds import Odds

npc_ids = [239]                 # npc.king_dragon (loader validation;
                                # registration resolves spec.npc_types)

spec = boss(
    "npc.king_dragon",
    stats=dict(attack_rate=4, aggression_radius=8),
    abilities={
        "melee": ability(
            anim="seq.dragon_attack",
            hit=Hit(Roll(0, 25), "melee"),
        ),
        "dragonfire": ability(
            anim="seq.dragon_firebreath_all_attack",
            projectile=Projectile(
                spotanim="spotanim.dragon_ranged_fire_attack",
                travel="projanim.dragonfire",
                hit=Hit(Roll(0, 65), "dragonfire"),
            ),
        ),
        "poison_breath": ability(
            anim="seq.dragon_firebreath_all_attack",
            projectile=Projectile(
                spotanim="spotanim.dragon_ranged_toxic_attack",
                travel="projanim.dragonfire",
                hit=Hit(Roll(0, 50), "dragonfire"),
            ),
            poison=Poison(damage=8, chance=1, out_of=3),
        ),
        "freeze_breath": ability(
            anim="seq.dragon_firebreath_all_attack",
            projectile=Projectile(
                spotanim="spotanim.dragon_ranged_ice_attack",
                travel="projanim.dragonfire",
                hit=Hit(Roll(0, 50), "dragonfire"),
            ),
            freeze=Freeze(ticks=10, chance=1, out_of=3),
        ),
        "shock_breath": ability(
            anim="seq.dragon_firebreath_all_attack",
            projectile=Projectile(
                spotanim="spotanim.dragon_ranged_lightning_attack",
                travel="projanim.dragonfire",
                hit=Hit(Roll(0, 50), "dragonfire"),
            ),
            # Kotlin: attack overrides amount(1); the block defaults
            # amount(2)/odds(1, 3) are declared AFTER the stat lines
            # and still apply — StatDrainBuilder resolves at build().
            stat_drain=StatDrainBuilder()
            .stat("stat.attack", amount=1, odds=Odds(1, 3))
            .stat("stat.strength")
            .stat("stat.defence")
            .stat("stat.ranged")
            .stat("stat.magic")
            .amount(2)
            .odds(1, 3)
            .build(),
        ),
    },
    phases={
        "combat": phase(selector=weighted(
            ("melee", 3, WithinMeleeRange),
            ("dragonfire", 3),
            ("poison_breath", 1),
            ("freeze_breath", 1),
            ("shock_breath", 1),
        )),
    },
)

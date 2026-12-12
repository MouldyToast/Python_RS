# content/bosses/chaos_elemental/spec.py — written from boss_data_card v6
# output + Elvarg combat method audit data.
#
# Data sources:
#   boss_data_card v6 --npc 2054:
#     NPC ID 2054, sym npc.chaoselemental, attack_rate=4 (wiki),
#     max_hit=28 (wiki, all styles), size=3.
#     9/9 spotanims classified, 3 complete triplets:
#       madness:   travel=551, launch=550, impact=552
#       confusion: travel=554, launch=553, impact=555
#       discord:   travel=557, launch=556, impact=558
#     1 combat anim: seq.chaoselemental_attack (3146).
#
#   Elvarg ChaosElementalCombatMethod.java (audit-verified):
#     All 3 attacks use same anim (character.getAttackAnim()).
#     All 3 are projectiles with Elvarg args (40, 70, 31, 43).
#     discord=557 (Elvarg has bug using 558 _impact; correct is 557 _travel).
#     madness=551 → disarm special (10% chance, unequips random gear).
#     confusion=554 → teleport special (10% chance, moves player).
#     Randomly picks melee/ranged/magic combat type each attack.
#     Impact graphics: melee=869, ranged=867, magic=868
#       (barbassault_egg explosions — generic reuse, not boss-specific).
#
# What this spec covers:
#   ✅ All 3 projectile attacks with correct spotanim triplets
#   ✅ Attack rate, max hit from wiki
#   ✅ Equal-weight random selector (all 3 attack types)
#   ⚠  Disarm/teleport specials are placeholders (need Run() callbacks)
#   ⚠  Impact graphics (867-869) not wired — barbassault egg explosions
#      are reused generics, not in the boss's spotanim search results
#   ⚠  projanim.magic_spell used as flight config — Elvarg args
#      (delay=40, speed=70, startH=31, endH=43) don't map directly
#      to our tuple format. Needs in-game tuning.

"""Chaos Elemental — hand-written boss spec."""

from api.bosses.dsl.boss_dsl import ability, boss, phase, weighted
from api.bosses.spec.damage_expr import Roll
from api.bosses.spec.effect import Hit, Projectile

npc_ids = [2054]

spec = boss(
    "npc.chaoselemental",
    stats=dict(attack_rate=4),
    abilities={
        # Discord — default attack (no special effect).
        # Elvarg: DEFAULT(558) is a bug; correct travel ID is 557.
        # Triplet: 556 _casting (launch), 557 _travel, 558 _impact.
        "discord": ability(
            anim="seq.chaoselemental_attack",
            projectile=Projectile(
                spotanim=557,   # chaoselemental_spotanim_discord_travel
                travel="projanim.magic_spell",  # TODO: tune in-game
                hit=Hit(Roll(0, 28), "magic"),  # wiki
                launch=556,     # chaoselemental_spotanim_discord_casting
                impact=558,     # chaoselemental_spotanim_discord_impact
            ),
        ),
        # Madness — disarm attack (10% chance to unequip random gear).
        # Triplet: 550 _casting, 551 _travel, 552 _impact.
        "madness": ability(
            anim="seq.chaoselemental_attack",
            projectile=Projectile(
                spotanim=551,   # chaoselemental_spotanim_madness_travel
                travel="projanim.magic_spell",
                hit=Hit(Roll(0, 28), "ranged"),  # wiki
                launch=550,     # chaoselemental_spotanim_madness_casting
                impact=552,     # chaoselemental_spotanim_madness_impact
            ),
            # TODO: disarm effect — unequips a random worn item to
            # inventory. Needs a Run() callback or custom Effect.
            # Elvarg: 20% chance after hit (Misc.getRandom(100) <= 20).
        ),
        # Confusion — teleport attack (10% chance to move player).
        # Triplet: 553 _casting, 554 _travel, 555 _impact.
        "confusion": ability(
            anim="seq.chaoselemental_attack",
            projectile=Projectile(
                spotanim=554,   # chaoselemental_spotanim_confusion_travel
                travel="projanim.magic_spell",
                hit=Hit(Roll(0, 28), "melee"),  # wiki
                launch=553,     # chaoselemental_spotanim_confusion_casting
                impact=555,     # chaoselemental_spotanim_confusion_impact
            ),
            # TODO: teleport effect — moves player up to 4 tiles in
            # random direction. Needs a Run() callback or custom Effect.
            # Elvarg: 20% chance after hit.
        ),
    },
    phases={
        # Elvarg: randomly picks combat type each attack (equal weight).
        # All 3 are ungated (no WithinMeleeRange) because the Chaos
        # Elemental uses projectiles for every style — even melee-type
        # damage is delivered via projectile, not adjacent-only.
        "combat": phase(selector=weighted(
            ("discord", 1),
            ("madness", 1),
            ("confusion", 1),
        )),
    },
)

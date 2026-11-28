# content/npcs — generated 2026-07-18 by npc_content_generator v5.1
# Routing: hand-written spec (dual melee/ranged), replaces melee template.

"""Tok-Xil — dual melee/ranged (cb 135 variant)."""

from api.bosses.dsl.boss_dsl import ability, boss, phase, weighted
from api.bosses.spec.condition import WithinMeleeRange
from api.bosses.spec.effect import Hit, Projectile, Sound
from api.bosses.runtime.effect_interpreter import NpcRoll

npc_ids = [141]

spec = boss(
    "npc.poh_tok_xil",
    stats=dict(attack_rate=4, aggression_radius=15),
    abilities={
        "melee": ability(
            anim=2628, sound=Sound(598),
            hit=Hit(NpcRoll(), "melee"),
        ),
        "ranged": ability(
            anim=2633, sound=Sound(601),
            projectile=Projectile(
                spotanim=443,
                travel=(260, 20, 40, 5, 10, 0, 5),
                hit=Hit(NpcRoll(), "ranged"),
                hit_sound=1184,
            ),
        ),
    },
    phases={"combat": phase(selector=weighted(
        ("melee", 1, WithinMeleeRange),
        ("ranged", 1),
    ))},
)
max_hit = 19                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 120, "strength": 180, "defence": 90, "hitpoints": 60, "magic": 90, "ranged": 180}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = "I don't like the look of those spines..."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2633    # magmaquris_spine_attack
block_anim = 2629     # magmaquris_defend
death_anim = 2630     # magmaquris_death
death_anim_ticks = 3
extra_anims = {'magmaquris_punch': 2628}   # db — review for spec use

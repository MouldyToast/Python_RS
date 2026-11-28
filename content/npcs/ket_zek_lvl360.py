# content/npcs — generated 2026-07-18 by npc_content_generator v5.1
# Routing: hand-written spec (dual melee/magic), replaces spell_caster template.

"""Ket-Zek — dual melee/magic (Fight Caves cb 360)."""

from api.bosses.dsl.boss_dsl import ability, boss, phase, weighted
from api.bosses.spec.condition import WithinMeleeRange
from api.bosses.spec.effect import Hit, Projectile, Sound
from api.bosses.runtime.effect_interpreter import NpcRoll

npc_ids = [3125, 3126]

spec = boss(
    "npc.tzhaar_fightcave_swarm_5a",
    "npc.tzhaar_fightcave_swarm_5b",
    stats=dict(attack_rate=4, aggression_radius=15),
    abilities={
        "melee": ability(
            anim=2644, sound=Sound(598),
            hit=Hit(NpcRoll(), "melee"),
        ),
        "magic": ability(
            anim=2647, sound=Sound(598),
            projectile=Projectile(
                spotanim=445,
                travel=(500, 20, 40, 5, 10, 0, 5),
                hit=Hit(NpcRoll(), "magic"),
                impact=446,
            ),
        ),
    },
    phases={"combat": phase(selector=weighted(
        ("melee", 1, WithinMeleeRange),
        ("magic", 1),
    ))},
)
attack_rate = 4                # wiki attack_speed
attack_style = 'magic, stab'        # wiki
# max_hit above is first of wiki "52 (Magic), 55 (Melee)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 320, "strength": 480, "defence": 240, "hitpoints": 160, "magic": 240, "ranged": 480}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 60, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 160.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
examine = 'Good doggy-lizard-thing...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2644    # igniferum_attack
block_anim = 2645     # igniferum_defend
death_anim = 2646     # igniferum_death
death_anim_ticks = 3
extra_anims = {'igniferum_ranged': 2647, 'igniferum_fire_launch_travel': 2648, 'igniferum_fire_launch_impact': 2649}   # db — review for spec use

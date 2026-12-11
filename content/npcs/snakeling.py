# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Snakeling."""
from api.bosses.dsl.boss_dsl import ability, boss, phase, rotation
from api.bosses.spec.damage_expr import Accuracy, Roll
from api.bosses.spec.effect import Hit, Sound


npc_ids = [2045]
max_hit = 15                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'stab'        # wiki
aggressive = False            # Zulrah engages it after the spawn animation
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 140, "strength": 138, "defence": 1, "hitpoints": 1, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 120, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -40, "dslash": -40, "dcrush": -40, "dmagic": -40, "dlight": -40, "dstandard": -40, "dheavy": -40}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
xp_bonus = 2.5   # wiki
examine = 'Spawn of Zulrah.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1741    # snakeboss_pet_attack
block_anim = 1742     # snakeboss_pet_defend
death_anim = 2408     # snakeboss_pet_death
death_anim_ticks = 2
extra_anims = {'snakeboss_pet_spawn': 2413}   # db — review for spec use

spec = boss(
    "npc.2045",
    stats=dict(attack_rate=attack_rate),
    abilities={
        "bite": ability(
            anim=attack_anim,
            sound=Sound(794),
            hit=Hit(Accuracy(Roll(0, max_hit)), "melee"),
        ),
    },
    phases={"combat": phase(selector=rotation("bite"))},
)

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Chicken."""
template = "melee"
npc_ids = [1173, 1174, 2804, 2805, 2806, 3316, 3661, 3662, 9488, 10494, 10495, 10496, 10497]
max_hit = 0                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 3, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": -47, "strbns": -42, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -42, "dslash": -42, "dcrush": -42, "dmagic": -42, "dlight": -42, "dstandard": -42, "dheavy": -42}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 3.0, "category": 'Birds', "masters": ['turael', 'spria']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Yep. Definitely a chicken.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5387    # lore_chicken_attack
block_anim = 5388     # lore_chicken_defend
death_anim = 5389     # lore_chicken_death
death_anim_ticks = 6

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Key (medium)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.raw_chicken"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.feather", "weight": 64, "count": 5},   # wiki
            {"obj": "obj.feather", "weight": 32, "count": 15},   # wiki
            {"nothing": True, "weight": 32},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 300, "clue": "beginner"},   # wiki
    ],
}

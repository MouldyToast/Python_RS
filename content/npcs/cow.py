# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Cow."""
template = "melee"
npc_ids = [2790, 2791, 2793, 2795, 5842, 6401]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 45                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 8, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": -15, "strbns": -15, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -21, "dslash": -21, "dcrush": -21, "dmagic": -21, "dlight": -21, "dstandard": -21, "dheavy": -21}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 8.0, "category": 'Cows', "masters": ['turael', 'spria']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Converts grass to beef.'   # wiki

drops = {
    "always": [
        {"obj": "obj.cow_hide"},   # wiki
        {"obj": "obj.raw_beef"},   # wiki
        {"obj": "obj.bones"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 128, "clue": "beginner"},   # wiki
    ],
}

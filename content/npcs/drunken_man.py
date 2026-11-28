# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Drunken man."""
template = "melee"
npc_ids = [3263]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 3, "defence": 1, "hitpoints": 7, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -21, "dslash": -21, "dcrush": -21, "dmagic": -21, "dlight": -21, "dstandard": -21, "dheavy": -21}   # wiki (cache params win at runtime until file-first refactor)
examine = "One of Gielinor's many citizens, currently incapacitated by alcohol."   # wiki

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Key (medium)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): main weights sum 151 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 151,
        "entries": [
            {"obj": "obj.bronze_med_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_dagger", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.bolt", "weight": 22, "count": "2..12"},   # wiki
            {"obj": "obj.bronze_arrow", "weight": 3, "count": 7},   # wiki
            {"obj": "obj.earthrune", "weight": 2, "count": 4},   # wiki
            {"obj": "obj.firerune", "weight": 2, "count": 6},   # wiki
            {"obj": "obj.mindrune", "weight": 2, "count": 9},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 38, "count": 3},   # wiki
            {"obj": "obj.coins", "weight": 23, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 9, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 15},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 25},   # wiki
            {"nothing": True, "weight": 8},   # wiki
            {"obj": "obj.fishing_bait", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.copper_ore", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.earth_talisman", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.cabbage", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 23},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 90, "clue": "beginner"},   # wiki
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
    ],
}

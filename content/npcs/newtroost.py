# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Newtroost."""
template = "melee"
npc_ids = [3605]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 18, "strength": 16, "defence": 17, "hitpoints": 18, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Since when did newts have beaks?'   # wiki

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.eye_of_newt", "count": "4..10"},   # wiki
    ],
    "main": {
        "total": 10,
        "entries": [
            {"obj": "obj.tol_tea", "weight": 1, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.tol_rune_sack", "num": 3, "den": 20},   # wiki
        ],
    },
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Unicow."""
template = "melee"
npc_ids = [3601]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 18, "strength": 26, "defence": 22, "hitpoints": 24, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Half unicorn, half cow.'   # wiki

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.unicorn_horn", "count": "2..4"},   # wiki
    ],
    "main": {
        "total": 20,
        "entries": [
            {"obj": "obj.tol_green_sack", "weight": 3, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.tol_tea", "num": 1, "den": 10},   # wiki
        ],
    },
}

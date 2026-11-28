# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Barbarian."""
template = "melee"
npc_ids = [3055, 3057, 3058, 3062, 3069]
max_hit = 3                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 15, "strength": 14, "defence": 10, "hitpoints": 24, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 9, "strbns": 15, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 3, "dcrush": 2, "dmagic": -3, "dlight": 2, "dstandard": 2, "dheavy": 2}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Alberich, a fierce barbarian warrior.'   # wiki

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Key (medium)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.iron_axe", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.bronze_battleaxe", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.iron_mace", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.bronze_arrow", "weight": 4, "count": 10},   # wiki
            {"obj": "obj.chaosrune", "weight": 4, "count": 3},   # wiki
            {"obj": "obj.iron_arrow", "weight": 3, "count": 8},   # wiki
            {"obj": "obj.earthrune", "weight": 3, "count": 5},   # wiki
            {"obj": "obj.mindrune", "weight": 2, "count": 10},   # wiki
            {"obj": "obj.firerune", "weight": 2, "count": 8},   # wiki
            {"obj": "obj.lawrune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 42, "count": 8},   # wiki
            {"obj": "obj.coins", "weight": 9, "count": 12},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 25},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 32},   # wiki
            {"nothing": True, "weight": 32},   # wiki
            {"obj": "obj.cooked_meat", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.tin_ore", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.amulet_mould", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.beer", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.fur", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.flier", "weight": 1, "count": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 55, "clue": "beginner"},   # wiki
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
    ],
}

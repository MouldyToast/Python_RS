# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dwarf."""
template = "melee"
npc_ids = [1408]
max_hit = 2                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'stab'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 6, "strength": 6, "defence": 6, "hitpoints": 10, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 5, "strbns": 7, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 5, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 10.0, "category": 'Dwarves', "masters": ['turael', 'spria']}   # wiki
examine = 'A dwarven worker.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 99      # dwarf_attack
block_anim = 100      # dwarf_block
death_anim = 102      # dwarf_death
death_anim_ticks = 1
extra_anims = {'dwarf_stone_throw_launch': 922, 'dwarf_crossbow_attack': 7863}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.bronze_pickaxe", "weight": 13, "count": 1},   # wiki
            {"obj": "obj.bronze_med_helm", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.bronze_battleaxe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_battleaxe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.bolt", "weight": 7, "count": "2..12"},   # wiki
            {"obj": "obj.chaosrune", "weight": 4, "count": 2},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 15, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 30},   # wiki
            {"nothing": True, "weight": 23},   # wiki
            {"obj": "obj.hammer", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.bronze_bar", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.iron_ore", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.tin_ore", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.copper_ore", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.iron_bar", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.coal", "weight": 2, "count": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 100, "clue": "beginner"},   # wiki
    ],
}

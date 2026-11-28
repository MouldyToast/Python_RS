# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Mammoth."""
template = "melee"
npc_ids = [6604]
max_hit = 7                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 70                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 55, "strength": 60, "defence": 50, "hitpoints": 130, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 130.0, "category": 'Mammoths', "masters": ['krystilia']}   # wiki
examine = 'A woolly, elephantine monster.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 304     # mammoth_attack
block_anim = 305      # mammoth_block
death_anim = 307      # mammoth_death
death_anim_ticks = 1

# drops VERIFY (scraper): shared herb denominator 128 != main total 640
# drops VERIFY (scraper): shared rareDrop denominator 128 != main total 640
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 640,
        "entries": [
            {"obj": "obj.potato_seed", "weight": 30, "count": 3},   # wiki
            {"obj": "obj.onion_seed", "weight": 20, "count": 3},   # wiki
            {"obj": "obj.cabbage_seed", "weight": 16, "count": 3},   # wiki
            {"obj": "obj.tomato_seed", "weight": 14, "count": 3},   # wiki
            {"obj": "obj.sweetcorn_seed", "weight": 10, "count": 3},   # wiki
            {"obj": "obj.strawberry_seed", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.watermelon_seed", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.redberry_bush_seed", "weight": 30, "count": 2},   # wiki
            {"obj": "obj.cadavaberry_bush_seed", "weight": 20, "count": 2},   # wiki
            {"obj": "obj.dwellberry_bush_seed", "weight": 16, "count": 2},   # wiki
            {"obj": "obj.jangerberry_bush_seed", "weight": 14, "count": 2},   # wiki
            {"obj": "obj.whiteberry_bush_seed", "weight": 10, "count": 2},   # wiki
            {"obj": "obj.poisonivy_bush_seed", "weight": 10, "count": 2},   # wiki
            {"obj": "obj.barley_seed", "weight": 30, "count": 4},   # wiki
            {"obj": "obj.hammerstone_hop_seed", "weight": 20, "count": 4},   # wiki
            {"obj": "obj.asgarnian_hop_seed", "weight": 16, "count": 4},   # wiki
            {"obj": "obj.jute_seed", "weight": 14, "count": 4},   # wiki
            {"obj": "obj.yanillian_hop_seed", "weight": 10, "count": 4},   # wiki
            {"obj": "obj.krandorian_hop_seed", "weight": 8, "count": 4},   # wiki
            {"obj": "obj.wildblood_hop_seed", "weight": 2, "count": 4},   # wiki
            {"obj": "obj.apple_tree_seed", "weight": 18, "count": 1},   # wiki
            {"obj": "obj.banana_tree_seed", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.orange_tree_seed", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.curry_tree_seed", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.pineapple_tree_seed", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.papaya_tree_seed", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 8},   # wiki  VERIFY: access den 128 != total
            {"shared": "rareDrop", "weight": 2},   # wiki  VERIFY: access den 128 != total
        ],
        "separate_rolls": [
            {"obj": "obj.coins", "num": 13, "den": 128, "count": 30},   # wiki
            {"obj": "obj.coins", "num": 7, "den": 128, "count": 180},   # wiki
            {"obj": "obj.acorn", "num": 5, "den": 128},   # wiki
            {"obj": "obj.limpwurt_seed", "num": 5, "den": 128, "count": 2},   # wiki
            {"obj": "obj.1doseprayerrestore", "num": 5, "den": 128},   # wiki
            {"obj": "obj.steel_arrow", "num": 5, "den": 128, "count": 15},   # wiki
            {"obj": "obj.lobster", "num": 3, "den": 128, "count": 2},   # wiki
            {"obj": "obj.wilderness_fishing_bait", "num": 2, "den": 128, "count": 12},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 128, "clue": "medium"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}

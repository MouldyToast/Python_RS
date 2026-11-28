# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ork."""
template = "melee"
npc_ids = [2237, 2238, 2239, 2240]
max_hit = 12                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 15)   # wiki
stats = {"attack": 100, "strength": 100, "defence": 60, "hitpoints": 110, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 19, "strbns": 4, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 12, "dslash": 14, "dcrush": 13, "dmagic": 5, "dlight": 13, "dstandard": 13, "dheavy": 13}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Ugly, fierce and with a bad attitude.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4320    # ork_update_double_grip_attack
block_anim = 4322     # ork_update_defend
death_anim = 4321     # ork_update_death
death_anim_ticks = 8

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.bronze_2h_sword", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.bronze_battleaxe", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.bronze_dart", "weight": 5, "count": 2},   # wiki
            {"obj": "obj.bronze_halberd", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.bronze_scimitar", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.bronze_warhammer", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.iron_dart", "weight": 5, "count": 2},   # wiki
            {"obj": "obj.iron_longsword", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.iron_mace", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.iron_scimitar", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.steel_axe", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.steel_dagger", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.steel_mace", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.iron_spear", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.bronze_scimitar", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.bronze_med_helm", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.bronze_full_helm", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.bronze_platelegs", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.iron_chainbody", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.steel_med_helm", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 8},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 12},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 23},   # wiki
            {"obj": "obj.knife", "weight": 5, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
}

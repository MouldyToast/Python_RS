# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ice giant."""
template = "melee"
npc_ids = [2085, 2086, 2087, 2088, 2089, 13796, 13797]
max_hit = 7                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'slash'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 100)   # wiki
stats = {"attack": 40, "strength": 40, "defence": 40, "hitpoints": 70, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 29, "strbns": 31, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 3, "dcrush": 2, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 70.0, "category": 'Ice Giants', "masters": ['krystilia', 'vannaka']}   # wiki
examine = "He's got icicles in his beard."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4672    # giant_update_ice_attack
block_anim = 4671     # giant_update_ice_defend
death_anim = 4673     # giant_update_ice_death
death_anim_ticks = 8

# drops VERIFY (scraper): tertiary row skipped, unparseable rarity: 'Frozen tear' rarity=''
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.iron_2h_sword", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.black_kiteshield", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.steel_axe", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.steel_sword", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.iron_platelegs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_mace", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_sq_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_arrow", "weight": 6, "count": 5},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": 6},   # wiki
            {"obj": "obj.mindrune", "weight": 3, "count": 24},   # wiki
            {"obj": "obj.bodyrune", "weight": 3, "count": 37},   # wiki
            {"obj": "obj.lawrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.waterrune", "weight": 1, "count": 12},   # wiki
            {"obj": "obj.cosmicrune", "weight": 1, "count": 4},   # wiki
            {"obj": "obj.deathrune", "weight": 1, "count": 3},   # wiki
            {"obj": "obj.bloodrune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 32, "count": 117},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": 53},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 196},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 8},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 22},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 400},   # wiki
            {"obj": "obj.jug_wine", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mithril_ore", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.banana", "weight": 1, "count": 1},   # wiki
            {"shared": "gem", "weight": 4},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_ice_giant_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.arceuus_corpse_giant", "num": 1, "den": 21},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 40, "clue": "beginner"},   # wiki
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.champions_challenge_giant", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
        # {"num": 1, "den": 1026},  # VERIFY unresolved: wiki name 'Tooth half of key (moon key)'
    ],
}

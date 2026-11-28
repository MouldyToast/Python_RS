# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Moss giant."""
template = "melee"
npc_ids = [2090, 2091, 2092, 2093, 7262, 12844, 12845, 12846, 12847, 14422]
max_hit = 6                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 30, "strength": 30, "defence": 30, "hitpoints": 60, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 33, "strbns": 31, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 60.0, "category": 'Moss Giants', "masters": ['krystilia', 'vannaka']}   # wiki
examine = 'His beard seems to have a life of its own.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4658    # giant_update_moss_attack
block_anim = 4657     # giant_update_moss_defend
death_anim = 4659     # giant_update_moss_death
death_anim_ticks = 7

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.black_sq_shield", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.magic_staff", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_med_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mithril_sword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mithril_spear", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.lawrune", "weight": 4, "count": 3},   # wiki
            {"obj": "obj.airrune", "weight": 3, "count": 18},   # wiki
            {"obj": "obj.earthrune", "weight": 3, "count": 27},   # wiki
            {"obj": "obj.chaosrune", "weight": 3, "count": 7},   # wiki
            {"obj": "obj.naturerune", "weight": 3, "count": 6},   # wiki
            {"obj": "obj.cosmicrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.iron_arrow", "weight": 2, "count": 15},   # wiki
            {"obj": "obj.steel_arrow", "weight": 1, "count": 30},   # wiki
            {"obj": "obj.deathrune", "weight": 1, "count": 3},   # wiki
            {"obj": "obj.bloodrune", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 19, "count": 37},   # wiki
            {"obj": "obj.coins", "weight": 11, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 119},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 300},   # wiki
            {"obj": "obj.steel_bar", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.coal", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.spinach_roll", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 5},   # wiki
            {"shared": "gem", "weight": 4},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.rag_moss_giant_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.arceuus_corpse_giant", "num": 1, "den": 24},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 45, "clue": "beginner"},   # wiki
        {"obj": "obj.mossy_key", "num": 1, "den": 150},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.champions_challenge_giant", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}

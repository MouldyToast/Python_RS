# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Giant skeleton."""
template = "melee"
npc_ids = [680, 681]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 15                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 70, "strength": 70, "defence": 70, "hitpoints": 70, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 70.0, "category": 'Skeletons', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'A giant skeleton.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5499    # skeleton_update_giant_attack
block_anim = 5501     # skeleton_update_giant_defend
death_anim = 5503     # skeleton_update_giant_death
death_anim_ticks = 6
extra_anims = {'skeleton_update_giant_attack_transparent': 5500, 'skeleton_update_giant_defend_transparent': 5502, 'skeleton_update_giant_death_transparent': 5504, 'skeleton_update_giant_vary3_attack': 5507, 'skeleton_update_giant_vary3_defend': 5508, 'skeleton_update_giant_vary3_death': 5509}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_med_helm", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.steel_sword", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.steel_scimitar", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.steel_axe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_arrow", "weight": 2, "count": 24},   # wiki
            {"obj": "obj.airrune", "weight": 3, "count": 30},   # wiki
            {"obj": "obj.waterrune", "weight": 3, "count": 18},   # wiki
            {"obj": "obj.chaosrune", "weight": 3, "count": 8},   # wiki
            {"obj": "obj.cosmicrune", "weight": 1, "count": 4},   # wiki
            {"obj": "obj.lawrune", "weight": 2, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 25, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 24, "count": 20},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 50},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 90},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 120},   # wiki
            {"obj": "obj.iron_bar", "weight": 5, "count": 1},   # wiki
            {"shared": "herb", "weight": 13},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 128, "clue": "medium"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.champions_challenge_skeleton", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Skeleton."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [77, 78, 79, 80, 81, 10717, 10718, 10719, 10720, 10721]
max_hit = 4                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'slash'        # wiki
respawn = 60                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 24, "strength": 24, "defence": 24, "hitpoints": 17, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 15, "strbns": 14, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 9, "dslash": 11, "dcrush": -2, "dmagic": 1, "dlight": 4, "dstandard": 4, "dheavy": 4}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 17.0, "category": 'Skeletons', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
examine = 'Could do with gaining a few pounds.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5487    # skeleton_update_attack_sword
block_anim = 5489     # skeleton_update_defend
death_anim = 5491     # skeleton_update_death
death_anim_ticks = 6
extra_anims = {'skeleton_update_attack_weapon': 5485, 'skeleton_update_attack_weapon_transparent': 5486, 'skeleton_update_attack_sword_transparent': 5488, 'skeleton_update_defend_transparent': 5490, 'skeleton_update_death_transparent': 5492, 'skeleton_update_giant_attack': 5499, 'skeleton_update_giant_attack_transparent': 5500, 'skeleton_update_giant_defend': 5501, 'skeleton_update_giant_defend_transparent': 5502, 'skeleton_update_giant_death': 5503, 'skeleton_update_giant_death_transparent': 5504, 'skeleton_update_giant_vary3_attack': 5507, 'skeleton_update_giant_vary3_defend': 5508, 'skeleton_update_giant_vary3_death': 5509, 'skeleton_update_champion_attack': 5512, 'skeleton_update_champion_defend': 5513, 'skeleton_update_champion_death': 5514, 'skeleton_update_champ_spotanim': 5515, 'skeleton_update_gorilla_attack': 5519, 'skeleton_update_gorilla_defend': 5520, 'skeleton_update_gorilla_death': 5521, 'skeleton_update_thrall_spawn': 9048, 'skeleton_update_champion_attack_thrall': 13672, 'skeleton_update_champion_defend_thrall': 13673, 'skeleton_update_champion_death_thrall': 13674, 'skeleton_update_thrall_spawn_raised': 13684}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 148 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 148,
        "entries": [
            {"obj": "obj.iron_med_helm", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.iron_sword", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.iron_axe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_scimitar", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 3, "count": 1215},   # wiki
            {"obj": "obj.waterrune", "weight": 3, "count": 9},   # wiki
            {"obj": "obj.chaosrune", "weight": 3, "count": 5},   # wiki
            {"obj": "obj.iron_arrow", "weight": 2, "count": 12},   # wiki
            {"obj": "obj.lawrune", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.cosmicrune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 44, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 25, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 25},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 45},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 65},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 1},   # wiki
            {"nothing": True, "weight": 8},   # wiki
            {"obj": "obj.bronze_bar", "weight": 5, "count": 1},   # wiki
            {"shared": "herb", "weight": 20},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 14, "condition": "wilderness"},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 100, "clue": "beginner"},   # wiki
        {"obj": "obj.champions_challenge_skeleton", "num": 1, "den": 5000},   # wiki
    ],
}

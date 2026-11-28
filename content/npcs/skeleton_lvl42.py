# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Skeleton."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [6446]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 36, "strength": 38, "defence": 30, "hitpoints": 42, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 40, "dcrush": 0, "dmagic": 0, "dlight": 40, "dstandard": 40, "dheavy": 40}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 42.0, "category": 'Skeletons', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = "How do you know if a skeleton's male or female?"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5487    # skeleton_update_attack_sword
block_anim = 5489     # skeleton_update_defend
death_anim = 5491     # skeleton_update_death
death_anim_ticks = 6
extra_anims = {'skeleton_update_attack_weapon': 5485, 'skeleton_update_attack_weapon_transparent': 5486, 'skeleton_update_attack_sword_transparent': 5488, 'skeleton_update_defend_transparent': 5490, 'skeleton_update_death_transparent': 5492, 'skeleton_update_giant_attack': 5499, 'skeleton_update_giant_attack_transparent': 5500, 'skeleton_update_giant_defend': 5501, 'skeleton_update_giant_defend_transparent': 5502, 'skeleton_update_giant_death': 5503, 'skeleton_update_giant_death_transparent': 5504, 'skeleton_update_giant_vary3_attack': 5507, 'skeleton_update_giant_vary3_defend': 5508, 'skeleton_update_giant_vary3_death': 5509, 'skeleton_update_champion_attack': 5512, 'skeleton_update_champion_defend': 5513, 'skeleton_update_champion_death': 5514, 'skeleton_update_champ_spotanim': 5515, 'skeleton_update_gorilla_attack': 5519, 'skeleton_update_gorilla_defend': 5520, 'skeleton_update_gorilla_death': 5521, 'skeleton_update_thrall_spawn': 9048, 'skeleton_update_champion_attack_thrall': 13672, 'skeleton_update_champion_defend_thrall': 13673, 'skeleton_update_champion_death_thrall': 13674, 'skeleton_update_thrall_spawn_raised': 13684}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_full_helm", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.bronze_axe", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.bronze_knife_p", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.steel_mace", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.oak_longbow", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.iron_dart", "weight": 3, "count": 5},   # wiki
            {"obj": "obj.steel_2h_sword", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.bronze_scimitar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_warhammer", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_kiteshield", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mithril_mace", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.black_warhammer", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.black_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_chainbody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.waterrune", "weight": 5, "count": 4},   # wiki
            {"obj": "obj.astralrune", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.steel_arrow", "weight": 3, "count": 9},   # wiki
            {"obj": "obj.mcannonball", "weight": 3, "count": 6},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 39},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 89},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 100},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 12},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 53},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 12},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 84},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 181},   # wiki
            {"obj": "obj.nails_bronze", "weight": 5, "count": 17},   # wiki
            {"obj": "obj.bullseye_lantern_nolens", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.3dosecombat", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.1dosefisherspotion", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.vial_water", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.stringstar", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.stafforb", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.gold_bar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_ore", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.ring_of_dueling_3", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.torch_unlit", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.nostringstar", "weight": 2, "count": 1},   # wiki
            {"shared": "herb", "weight": 2},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
        {"obj": "obj.champions_challenge_skeleton", "num": 1, "den": 5000},   # wiki
    ],
}

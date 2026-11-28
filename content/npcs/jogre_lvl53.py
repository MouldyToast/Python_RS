# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jogre."""
template = "melee"
npc_ids = [2094]
max_hit = 7                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 25)   # wiki
stats = {"attack": 43, "strength": 43, "defence": 43, "hitpoints": 60, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 22, "strbns": 20, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'An aggressive humanoid.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 128     # giant_attack
block_anim = 129      # giant_block
death_anim = 131      # giant_death
death_anim_ticks = 1
extra_anims = {'giant_frog_attack': 1793, 'giant_frog_block': 1794, 'giant_frog_death': 1795, 'giant_update_basic_defend': 4651, 'giant_update_basic_attack': 4652, 'giant_update_basic_death': 4653, 'giant_update_moss_defend': 4657, 'giant_update_moss_attack': 4658, 'giant_update_moss_death': 4659, 'giant_update_fire_walk': 4660, 'giant_update_fire_sword_walk': 4661, 'giant_update_fire_ready': 4662, 'giant_update_fire_sword_ready': 4663, 'giant_update_fire_defend': 4664, 'giant_update_fire_sword_defend': 4665, 'giant_update_fire_attack': 4666, 'giant_update_fire_sword_attack': 4667, 'giant_update_fire_death': 4668, 'giant_update_ice_defend': 4671, 'giant_update_ice_attack': 4672, 'giant_update_ice_death': 4673, 'giant_rat_update_attack': 4933, 'giant_rat_update_defend': 4934, 'giant_rat_update_death': 4935, 'giant_eagle_attack': 5281, 'giant_eagle_death': 5282, 'giant_champion_attack': 6368, 'giant_champion_death': 6369, 'giant_champion_defend': 6370, 'giant_rat_update_death_fast': 8334, 'giant_ants_attack': 13027, 'giant_ants_death': 13028, 'giant_ants_defend': 13029}   # db — review for spec use

# drops VERIFY (scraper): shared herb: unparseable access rate ''
drops = {
    "always": [
        {"obj": "obj.tbwt_jogre_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 129,
        "entries": [
            {"obj": "obj.bronze_spear", "weight": 30, "count": 1},   # wiki
            {"obj": "obj.iron_spear", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.naturerune", "weight": 10, "count": 2},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": 10},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.steel_javelin", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.unidentified_rogues_purse", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.unidentified_snake_weed", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.village_trade_sticks", "weight": 27, "count": 22},   # wiki
            {"obj": "obj.pineapple", "weight": 8, "count": 2},   # wiki
            {"obj": "obj.knife", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.bones", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.big_bones", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.big_bones", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.bones", "weight": 2, "count": 1},   # wiki
            {"nothing": True, "weight": 2},   # wiki
            {"shared": "herb", "weight": 6},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_jogre_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 129, "clue": "medium"},   # wiki
        {"obj": "obj.champions_challenge_jogre", "num": 1, "den": 5000},   # wiki
    ],
}

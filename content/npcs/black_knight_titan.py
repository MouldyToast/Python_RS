# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Black Knight Titan."""
template = "melee"
npc_ids = [4067, 6360]
max_hit = 15                    # wiki
attack_rate = 7                # cache param_14
attack_style = 'crush'        # wiki
respawn = 5                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 91, "strength": 100, "defence": 91, "hitpoints": 142, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 27, "strbns": 22, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 18, "dslash": 27, "dcrush": 18, "dmagic": 1000, "dlight": 1000, "dstandard": 1000, "dheavy": 1000}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = -75.0   # wiki
examine = 'He looks mean and powerful.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 128     # giant_attack
block_anim = 129      # giant_block
death_anim = 131      # giant_death
death_anim_ticks = 1
extra_anims = {'giant_frog_attack': 1793, 'giant_frog_block': 1794, 'giant_frog_death': 1795, 'giant_update_basic_defend': 4651, 'giant_update_basic_attack': 4652, 'giant_update_basic_death': 4653, 'giant_update_moss_defend': 4657, 'giant_update_moss_attack': 4658, 'giant_update_moss_death': 4659, 'giant_update_fire_walk': 4660, 'giant_update_fire_sword_walk': 4661, 'giant_update_fire_ready': 4662, 'giant_update_fire_sword_ready': 4663, 'giant_update_fire_defend': 4664, 'giant_update_fire_sword_defend': 4665, 'giant_update_fire_attack': 4666, 'giant_update_fire_sword_attack': 4667, 'giant_update_fire_death': 4668, 'giant_update_ice_defend': 4671, 'giant_update_ice_attack': 4672, 'giant_update_ice_death': 4673, 'giant_rat_update_attack': 4933, 'giant_rat_update_defend': 4934, 'giant_rat_update_death': 4935, 'giant_eagle_attack': 5281, 'giant_eagle_death': 5282, 'giant_champion_attack': 6368, 'giant_champion_death': 6369, 'giant_champion_defend': 6370, 'giant_rat_update_death_fast': 8334, 'giant_ants_attack': 13027, 'giant_ants_death': 13028, 'giant_ants_defend': 13029}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Key (medium)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.iron_dagger", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.iron_full_helm", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.iron_kiteshield", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.steel_longsword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_arrow", "weight": 6, "count": 3},   # wiki
            {"obj": "obj.firerune", "weight": 3, "count": 15},   # wiki
            {"obj": "obj.waterrune", "weight": 3, "count": 7},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.steel_arrow", "weight": 2, "count": 10},   # wiki
            {"obj": "obj.mindrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.cosmicrune", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": 6},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.deathrune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 14, "count": 38},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 52},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 15},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 8},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 88},   # wiki
            {"obj": "obj.limpwurt_root", "weight": 11, "count": 1},   # wiki
            {"obj": "obj.beer", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.body_talisman", "weight": 2, "count": 1},   # wiki
            {"nothing": True, "weight": 1},   # wiki
            {"obj": "obj.hillgiant_boss_key", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 7},   # wiki
            {"shared": "seed", "weight": 18},   # wiki
            {"shared": "gem", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_giant", "num": 1, "den": 25},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 50, "clue": "beginner"},   # wiki
        {"obj": "obj.champions_challenge_giant", "num": 1, "den": 5000},   # wiki
    ],
}

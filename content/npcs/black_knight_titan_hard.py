# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Black Knight Titan (hard)."""
template = "melee"
npc_ids = [6299]
max_hit = 28                    # wiki
attack_rate = 7                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 182, "strength": 200, "defence": 91, "hitpoints": 255, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 27, "strbns": 22, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 18, "dslash": 27, "dcrush": 18, "dmagic": 1000, "dlight": 1000, "dstandard": 1000, "dheavy": 1000}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 5.0   # wiki
examine = 'He looks mean and powerful.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 128     # giant_attack
block_anim = 129      # giant_block
death_anim = 131      # giant_death
death_anim_ticks = 1
extra_anims = {'giant_frog_attack': 1793, 'giant_frog_block': 1794, 'giant_frog_death': 1795, 'giant_update_basic_defend': 4651, 'giant_update_basic_attack': 4652, 'giant_update_basic_death': 4653, 'giant_update_moss_defend': 4657, 'giant_update_moss_attack': 4658, 'giant_update_moss_death': 4659, 'giant_update_fire_walk': 4660, 'giant_update_fire_sword_walk': 4661, 'giant_update_fire_ready': 4662, 'giant_update_fire_sword_ready': 4663, 'giant_update_fire_defend': 4664, 'giant_update_fire_sword_defend': 4665, 'giant_update_fire_attack': 4666, 'giant_update_fire_sword_attack': 4667, 'giant_update_fire_death': 4668, 'giant_update_ice_defend': 4671, 'giant_update_ice_attack': 4672, 'giant_update_ice_death': 4673, 'giant_rat_update_attack': 4933, 'giant_rat_update_defend': 4934, 'giant_rat_update_death': 4935, 'giant_eagle_attack': 5281, 'giant_eagle_death': 5282, 'giant_champion_attack': 6368, 'giant_champion_death': 6369, 'giant_champion_defend': 6370, 'giant_rat_update_death_fast': 8334, 'giant_ants_attack': 13027, 'giant_ants_death': 13028, 'giant_ants_defend': 13029}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}

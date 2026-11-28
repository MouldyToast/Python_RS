# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Kolodion — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [1606]
spell = "fire_wave"          # inferred: wiki max_hit=20        VERIFY
max_hit = 20                    # wiki
attack_rate = 7                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 55, "strength": 70, "defence": 72, "hitpoints": 65, "magic": 50, "ranged": 1}   # wiki
slayer = {"category": 'No'}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
examine = "He's a shape-shifter."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 128     # giant_attack
block_anim = 129      # giant_block
death_anim = 131      # giant_death
death_anim_ticks = 1
extra_anims = {'giant_frog_attack': 1793, 'giant_frog_block': 1794, 'giant_frog_death': 1795, 'giant_update_basic_defend': 4651, 'giant_update_basic_attack': 4652, 'giant_update_basic_death': 4653, 'giant_update_moss_defend': 4657, 'giant_update_moss_attack': 4658, 'giant_update_moss_death': 4659, 'giant_update_fire_walk': 4660, 'giant_update_fire_sword_walk': 4661, 'giant_update_fire_ready': 4662, 'giant_update_fire_sword_ready': 4663, 'giant_update_fire_defend': 4664, 'giant_update_fire_sword_defend': 4665, 'giant_update_fire_attack': 4666, 'giant_update_fire_sword_attack': 4667, 'giant_update_fire_death': 4668, 'giant_update_ice_defend': 4671, 'giant_update_ice_attack': 4672, 'giant_update_ice_death': 4673, 'giant_rat_update_attack': 4933, 'giant_rat_update_defend': 4934, 'giant_rat_update_death': 4935, 'giant_eagle_attack': 5281, 'giant_eagle_death': 5282, 'giant_champion_attack': 6368, 'giant_champion_death': 6369, 'giant_champion_defend': 6370, 'giant_rat_update_death_fast': 8334, 'giant_ants_attack': 13027, 'giant_ants_death': 13028, 'giant_ants_defend': 13029}   # db — review for spec use

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Goblin."""
template = "melee"
npc_ids = [674]
max_hit = 1                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
respawn = 35                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 12.0, "category": 'Goblins'}   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6188    # slice_surface_goblin_squat_attack_spear
block_anim = 6183     # slice_surface_goblin_defend
death_anim = 6182     # slice_surface_goblin_death
death_anim_ticks = 3
extra_anims = {'slice_surface_goblin_squat_unarmed_attack': 6184, 'slice_surface_goblin_squat_ready_spear': 6186, 'slice_surface_goblin_squat_walk_spear': 6187, 'slice_surface_goblin_squat_spear_attack_shield': 6199, 'slice_surface_goblin_squat_shield_spear_ready': 6200}   # db — review for spec use

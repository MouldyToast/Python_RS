# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Giant goblin."""
template = "melee"
npc_ids = [12452]
max_hit = 27                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 150, "strength": 150, "defence": 200, "hitpoints": 1000, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 120, "strbns": 43, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -15, "dslash": -15, "dcrush": -15, "dmagic": -15, "dlight": -15, "dstandard": -15, "dheavy": -15}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Goblins', "masters": ['turael', 'spria']}   # wiki
examine = 'An ugly green creature.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6188    # slice_surface_goblin_squat_attack_spear
block_anim = 6183     # slice_surface_goblin_defend
death_anim = 6182     # slice_surface_goblin_death
death_anim_ticks = 3
extra_anims = {'slice_surface_goblin_squat_unarmed_attack': 6184, 'slice_surface_goblin_squat_ready_spear': 6186, 'slice_surface_goblin_squat_walk_spear': 6187, 'slice_surface_goblin_squat_spear_attack_shield': 6199, 'slice_surface_goblin_squat_shield_spear_ready': 6200}   # db — review for spec use

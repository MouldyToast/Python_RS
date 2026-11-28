# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Goblin."""
template = "melee"
npc_ids = [677, 678, 3047, 3048]
attack_rate = 6                # cache param_14
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {}                     # no wiki data
examine = 'An ugly green creature.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 310     # goblin_attack_armed
block_anim = 312      # goblin_block
death_anim = 313      # goblin_death
death_anim_ticks = 1
extra_anims = {'goblin_attack_unarmed': 309, 'goblin_ready_spear': 1737, 'goblin_walk_spear': 1738, 'goblin_update_casting_spotanim': 6133}   # db — review for spec use

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Maxilla beast."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [16233]
max_hit = 53                    # wiki
attack_rate = 4                # default
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"hitpoints": 200}   # wiki
slayer = {"masters": ['<!-- if not a slayer monster', 'remove this parameter -->']}   # wiki
examine = "Given the empty sockets where the eyes should be, it's safe to say this creature is blind."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4925    # bear_rework_attack
block_anim = 4927     # bear_rework_defend
death_anim = 4929     # bear_rework_death
death_anim_ticks = 3
extra_anims = {'bear_rework_cub_attack': 4926, 'bear_rework_cub_defend': 4928, 'bear_rework_cub_death': 4930}   # db — review for spec use

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Golem."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [2836]
attack_rate = 4                # default
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 35, "strength": 60, "defence": 30, "hitpoints": 70, "magic": 1, "ranged": 1}   # wiki
slayer = {"masters": ['<!-- if not a slayer monster', 'remove this parameter -->']}   # wiki
examine = 'A creature made from clay.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 153     # golem_attack
block_anim = 154      # golem_block
death_anim = 156      # golem_death
death_anim_ticks = 1
extra_anims = {'golem_ranged_attack': 5347, 'golem_rock_projectile_spotanim': 5348}   # db — review for spec use

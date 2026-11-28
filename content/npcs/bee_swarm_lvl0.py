# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bee Swarm."""
template = "melee"
npc_ids = [12823]
max_hit = 11                    # wiki
attack_rate = 1                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False}   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10823   # npc_colosseum_bees_attack_01
block_anim = 10822    # npc_colosseum_bees_idle_01 (idle fallback)
attack_sounds = ['synth_7989']
extra_anims = {'npc_colosseum_bees_spawn_01': 10821}   # db — review for spec use

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bee Swarm."""
template = "melee"
npc_ids = [13658]
max_hit = 11                    # wiki
attack_rate = 1                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 400, "strength": 100, "defence": 30, "hitpoints": 1500, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 200, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 10, "dcrush": 10, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
examine = 'Not the bees!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10823   # npc_colosseum_bees_attack_01
block_anim = 10822    # npc_colosseum_bees_idle_01 (idle fallback)
attack_sounds = ['synth_7989']
extra_anims = {'npc_colosseum_bees_spawn_01': 10821}   # db — review for spec use

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Grizzly bear."""
template = "melee"
npc_ids = [11989]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'typeless slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 20)   # wiki
stats = {"attack": 72, "strength": 72, "defence": 72, "hitpoints": 75, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 75.0, "category": 'Bears', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
examine = 'Eek! A bear!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4925    # bear_rework_attack
block_anim = 4927     # bear_rework_defend
death_anim = 4929     # bear_rework_death
death_anim_ticks = 3
extra_anims = {'bear_rework_cub_attack': 4926, 'bear_rework_cub_defend': 4928, 'bear_rework_cub_death': 4930}   # db — review for spec use

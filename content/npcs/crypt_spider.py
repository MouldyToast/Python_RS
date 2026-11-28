# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Crypt spider."""
template = "melee"
npc_ids = [1683]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 45, "strength": 47, "defence": 45, "hitpoints": 60, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 10, "dmagic": 17, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 45.0, "category": 'Spiders', "masters": ['turael', 'spria']}   # wiki
examine = 'Incey wincey.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6249    # small_spider_update_attack
block_anim = 6250     # small_spider_update_defend
death_anim = 6251     # small_spider_update_death
death_anim_ticks = 3
extra_anims = {'small_spider_update_attack_sound': 10039, 'small_spider_update_defend_sound': 10040}   # db — review for spec use

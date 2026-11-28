# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Blessed spider."""
template = "melee"
npc_ids = [4533, 8978]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 300                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 35, "strength": 35, "defence": 35, "hitpoints": 32, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 15, "dslash": 16, "dcrush": 7, "dmagic": 12, "dlight": 16, "dstandard": 16, "dheavy": 16}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 32.0, "category": 'Spiders', "masters": ['turael', 'spria']}   # wiki
examine = 'A nasty spider, blessed by Zamorak.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5327    # spider_update_attack
block_anim = 5320     # spider_update_defend_large
death_anim = 5321     # spider_update_death_large
death_anim_ticks = 3
extra_anims = {'spider_update_attack_large': 5319, 'spider_update_defend': 5328, 'spider_update_death': 5329, 'spider_update_tbw_bush_attack': 5333}   # db — review for spec use

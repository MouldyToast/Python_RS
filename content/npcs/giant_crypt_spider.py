# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Giant crypt spider."""
template = "melee"
npc_ids = [1684]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 65, "strength": 67, "defence": 65, "hitpoints": 80, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 10, "dmagic": 17, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 80.0, "category": 'Spiders', "masters": ['turael', 'spria']}   # wiki
examine = 'Not very incey wincey.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5327    # spider_update_attack
block_anim = 5320     # spider_update_defend_large
death_anim = 5321     # spider_update_death_large
death_anim_ticks = 3
extra_anims = {'spider_update_attack_large': 5319, 'spider_update_defend': 5328, 'spider_update_death': 5329, 'spider_update_tbw_bush_attack': 5333}   # db — review for spec use

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jungle spider."""
template = "melee"
npc_ids = [5243]
max_hit = 10                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 50, "strength": 30, "defence": 10, "hitpoints": 35, "magic": 10, "ranged": 1}   # wiki
bonuses = {"attbns": 100, "strbns": 100, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 35.8, "category": 'Spiders', "masters": ['turael', 'spria']}   # wiki
poisonous = {"damage": 1}   # wiki — poisons the player on hit
xp_bonus = 2.5   # wiki
examine = 'A very dangerous looking spider, with its fangs unsheathed.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5327    # spider_update_attack
block_anim = 5320     # spider_update_defend_large
death_anim = 5321     # spider_update_death_large
death_anim_ticks = 3
extra_anims = {'spider_update_attack_large': 5319, 'spider_update_defend': 5328, 'spider_update_death': 5329, 'spider_update_tbw_bush_attack': 5333}   # db — review for spec use

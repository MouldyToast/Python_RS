# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Poison spider."""
template = "ranged"
npc_ids = [11990]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 8                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'typeless ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 35, "hitpoints": 73, "magic": 1, "ranged": 45}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 63, "rngbns": 35, "dstab": 20, "dslash": 17, "dcrush": 10, "dmagic": 14, "dlight": 14, "dstandard": 14, "dheavy": 14}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 73.0, "category": 'Spiders', "masters": ['turael', 'spria', 'krystilia']}   # wiki
poisonous = {"damage": 6}   # wiki — poisons the player on hit
examine = 'I think this spider has been genetically modified.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5327    # spider_update_attack
block_anim = 5320     # spider_update_defend_large
death_anim = 5321     # spider_update_death_large
death_anim_ticks = 3
extra_anims = {'spider_update_attack_large': 5319, 'spider_update_defend': 5328, 'spider_update_death': 5329, 'spider_update_tbw_bush_attack': 5333}   # db — review for spec use

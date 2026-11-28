# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spawn of Sarachnis."""
template = "melee"
npc_ids = [8714]
max_hit = 13                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 150, "strength": 120, "defence": 50, "hitpoints": 30, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 50, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 50, "dcrush": 20, "dmagic": -10, "dlight": 150, "dstandard": 150, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 30.7, "category": 'Spiders', "masters": ['turael', 'spria']}   # wiki
xp_bonus = 2.5   # wiki
examine = 'Dedicated to protecting its mother.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8147    # hosdun_spider_boss_attack_melee
block_anim = 8320     # hosdun_spider_boss_idle (idle fallback)
death_anim = 8318     # hosdun_spider_boss_death
death_anim_ticks = 7
extra_anims = {'hosdun_spider_boss_attack_ranged': 4410}   # db — review for spec use

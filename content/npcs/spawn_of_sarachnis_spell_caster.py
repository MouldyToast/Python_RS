# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spawn of Sarachnis — spell caster."""
template = "spell_caster"
npc_ids = [8715]
spell = "earth_bolt"          # inferred: wiki max_hit=11        VERIFY
max_hit = 11                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 10, "strength": 10, "defence": 50, "hitpoints": 30, "magic": 100, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 50, "dcrush": 50, "dmagic": 150, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 30.0, "category": 'Spiders', "masters": ['turael', 'spria']}   # wiki
examine = 'Dedicated to protecting its mother.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8147    # hosdun_spider_boss_attack_melee
block_anim = 8320     # hosdun_spider_boss_idle (idle fallback)
death_anim = 8318     # hosdun_spider_boss_death
death_anim_ticks = 7
extra_anims = {'hosdun_spider_boss_attack_ranged': 4410}   # db — review for spec use

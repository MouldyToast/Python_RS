# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spindel's Spiderling."""
template = "melee"
npc_ids = [12001]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 15, "strength": 20, "defence": 1, "hitpoints": 5, "magic": 10, "ranged": 20}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = "It's more scared of you than you are of it... right?"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6249    # small_spider_update_attack
block_anim = 6250     # small_spider_update_defend
death_anim = 6251     # small_spider_update_death
death_anim_ticks = 3
extra_anims = {'small_spider_update_attack_sound': 10039, 'small_spider_update_defend_sound': 10040}   # db — review for spec use

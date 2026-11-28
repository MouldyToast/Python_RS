# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Kalrag."""
template = "melee"
npc_ids = [8993]
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 78, "strength": 78, "defence": 78, "hitpoints": 78, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 17, "dcrush": 12, "dmagic": 13, "dlight": 13, "dstandard": 13, "dheavy": 13}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = -75.0   # wiki
examine = 'A giant spider.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5327    # spider_update_attack
block_anim = 5320     # spider_update_defend_large
death_anim = 5321     # spider_update_death_large
death_anim_ticks = 3
extra_anims = {'spider_update_attack_large': 5319, 'spider_update_defend': 5328, 'spider_update_death': 5329, 'spider_update_tbw_bush_attack': 5333}   # db — review for spec use

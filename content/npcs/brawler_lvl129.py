# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Brawler."""
template = "melee"
npc_ids = [1737]
max_hit = 14                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 67, "strength": 132, "defence": 118, "hitpoints": 143, "magic": 0, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Mind your toes!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3897    # brawler_attack
block_anim = 3895     # brawler_defend
death_anim = 3894     # brawler_death
death_anim_ticks = 2
extra_anims = {'brawler_super_attack': 3896}   # db — review for spec use

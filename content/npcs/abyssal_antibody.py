# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Abyssal antibody."""
template = "melee"
npc_ids = [12372]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 50, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100}   # wiki
examine = 'Its only purpose is to protect and repair.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2187    # abyssal_pyramid_attack
block_anim = 2188     # abyssal_pyramid_defend
death_anim = 2189     # abyssal_pyramid_death
death_anim_ticks = 1
extra_anims = {'abyssal_pyramid_ranged_attack': 2186}   # db — review for spec use

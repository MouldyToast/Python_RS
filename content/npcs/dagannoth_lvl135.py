# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dagannoth."""
template = "melee"
npc_ids = [140]
max_hit = 22                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 114, "strength": 117, "defence": 98, "hitpoints": 142, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 50, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 50, "dstab": 50, "dslash": 50, "dcrush": 50, "dmagic": 50, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 5.0   # wiki
examine = 'A darkened horror from the ocean depths.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1341    # horror_dagannoth_attack
block_anim = 1340     # horror_dagannoth_defend
death_anim = 1342     # horror_dagannoth_death
death_anim_ticks = 3
extra_anims = {'horror_dagannoth_rangeattack': 1343}   # db — review for spec use

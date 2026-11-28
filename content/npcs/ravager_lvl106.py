# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ravager."""
template = "melee"
npc_ids = [1708]
max_hit = 17                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 67, "strength": 157, "defence": 53, "hitpoints": 83, "magic": 0, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Worse than termites!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3915    # ravager_attack
block_anim = 3916     # ravager_defend
death_anim = 3917     # ravager_death
death_anim_ticks = 3

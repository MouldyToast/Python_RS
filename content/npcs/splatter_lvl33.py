# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Splatter."""
template = "melee"
npc_ids = [1690]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 22, "strength": 22, "defence": 53, "hitpoints": 23, "magic": 22, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = "Don't burst its bubble!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3891    # splatter_attack
block_anim = 3890     # splatter_defend
death_anim = 3888     # splatter_death
death_anim_ticks = 3

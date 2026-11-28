# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Abyssal walker."""
template = "melee"
npc_ids = [12392]
max_hit = 18                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 20, "strength": 150, "defence": 95, "hitpoints": 120, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 5, "strbns": 10, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 75, "dslash": 75, "dcrush": 10, "dmagic": 75, "dlight": 75, "dstandard": 75, "dheavy": 75}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Apparently walks the Abyss.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2192    # abyssal_walker_attack
block_anim = 2193     # abyssal_walker_defend
death_anim = 2194     # abyssal_walker_death
death_anim_ticks = 1

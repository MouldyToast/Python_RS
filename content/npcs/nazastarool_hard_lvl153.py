# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Nazastarool (hard)."""
template = "melee"
npc_ids = [6338]
max_hit = 18                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 150, "strength": 140, "defence": 58, "hitpoints": 180, "magic": 0, "ranged": 0}   # wiki
bonuses = {"attbns": 15, "strbns": 15, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 5, "dslash": 5, "dcrush": 5, "dmagic": 5, "dlight": 5, "dstandard": 5, "dheavy": 5}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A giant skeleton of huge strength and devastating power.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5507    # skeleton_update_giant_vary3_attack
block_anim = 5508     # skeleton_update_giant_vary3_defend
death_anim = 5509     # skeleton_update_giant_vary3_death
death_anim_ticks = 9

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Webbed-winged Crow."""
template = "melee"
npc_ids = [16226]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 25)   # wiki
stats = {"attack": 160, "strength": 70, "defence": 50, "hitpoints": 50, "magic": 50, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
examine = 'An odd-looking crow.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 14191   # myq6_crow_attack
block_anim = 14190    # myq6_crow_idle (idle fallback)
death_anim = 14192    # myq6_crow_death
death_anim_ticks = 2

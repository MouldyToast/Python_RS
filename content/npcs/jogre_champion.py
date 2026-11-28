# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jogre Champion."""
template = "melee"
npc_ids = [3356]
max_hit = 10                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 86, "strength": 86, "defence": 86, "hitpoints": 120, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
poisonous = {"damage": 8}   # wiki — poisons the player on hit
examine = 'Champion of the jogres.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2930    # champions_jogre_attack
block_anim = 2931     # champions_jogre_ready (idle fallback)

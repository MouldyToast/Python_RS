# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Phantom Hand."""
template = "melee"
npc_ids = [10957, 10958]
max_hit = 6                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 100, "strength": 50, "defence": 8, "hitpoints": 12, "magic": 8, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Need a hand?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9076    # npc_hand_left_attack
block_anim = 9072     # npc_hand_left_idle (idle fallback)
death_anim = 9078     # npc_hand_left_death
death_anim_ticks = 2

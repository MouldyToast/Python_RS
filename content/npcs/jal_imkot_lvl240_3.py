# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jal-ImKot."""
template = "melee"
npc_ids = [12594]
max_hit = 49                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 81.0, "category": 'TzHaar'}   # wiki
xp_bonus = 7.5   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7597    # jalimkot_attack
block_anim = 7598     # jalimkot_defend
death_anim = 7599     # jalimkot_death
death_anim_ticks = 5

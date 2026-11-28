# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Reanimated scorpion."""
template = "melee"
npc_ids = [7022]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 11, "strength": 12, "defence": 11, "hitpoints": 15, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 5, "dslash": 15, "dcrush": 15, "dmagic": 5, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 15.0, "category": 'Scorpions', "masters": ['turael', 'spria']}   # wiki
examine = 'This creature has been dragged back from the grave.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6254    # scorpion_update_attack_tail
block_anim = 6255     # scorpion_update_defend
death_anim = 6256     # scorpion_update_death
death_anim_ticks = 5

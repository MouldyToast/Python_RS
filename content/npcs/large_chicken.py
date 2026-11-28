# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Large chicken."""
template = "melee"
npc_ids = [14510]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 10, "strength": 10, "defence": 10, "hitpoints": 30, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 15.0, "category": 'Birds', "masters": ['turael', 'spria']}   # wiki
examine = "That's a big one!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5387    # lore_chicken_attack
block_anim = 5388     # lore_chicken_defend
death_anim = 5389     # lore_chicken_death
death_anim_ticks = 6

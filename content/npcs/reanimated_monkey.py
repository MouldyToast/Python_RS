# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Reanimated monkey."""
template = "melee"
npc_ids = [7019]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 2, "strength": 2, "defence": 3, "hitpoints": 5, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 5.0, "category": 'Monkeys', "masters": ['turael', 'spria']}   # wiki
examine = 'This creature has been dragged back from the grave.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 220     # monkey_attack
block_anim = 221      # monkey_block
death_anim = 223      # monkey_death
death_anim_ticks = 1

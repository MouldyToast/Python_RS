# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Plague frog."""
template = "melee"
npc_ids = [11586]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 18, "strength": 10, "defence": 1, "hitpoints": 10, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A very smelly frog.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1011    # chompy_attack
block_anim = 6763     # chompy_update_defend
death_anim = 1022     # chompy_toad_death
death_anim_ticks = 2
extra_anims = {'chompy_update_attack': 6761, 'chompy_update_death': 6762}   # db — review for spec use

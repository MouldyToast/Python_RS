# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Fear reaper."""
template = "melee"
npc_ids = [1066]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 39, "strength": 41, "defence": 40, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'AHHHHH!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3812    # fear_attack
block_anim = 3811     # fear_parry
death_anim = 3813     # fear_death
death_anim_ticks = 3

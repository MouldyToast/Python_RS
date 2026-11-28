# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Head."""
template = "melee"
npc_ids = [5644, 5645]
max_hit = 20                    # wiki
attack_rate = 10                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 73, "strength": 186, "defence": 75, "hitpoints": 150, "magic": 50, "ranged": 50}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = "I'm glad I can't see the rest of it!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3731    # templetrek_tentacle_head_attack
block_anim = 3732     # templetrek_tentacle_head_defend
death_anim = 3733     # templetrek_tentacle_head_death
death_anim_ticks = 3

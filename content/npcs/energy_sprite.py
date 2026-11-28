# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Energy sprite."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [6624]
attack_rate = 4                # default
attack_style = 'none'        # wiki
respawn = 100                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 60, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A source of energy.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1040    # elemental_air_attack
block_anim = 1042     # elemental_air_defend
death_anim = 1041     # elemental_air_death
death_anim_ticks = 669

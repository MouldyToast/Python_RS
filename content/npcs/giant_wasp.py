# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Giant wasp."""
template = "melee"
npc_ids = [15438, 15439]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 20, "strength": 22, "defence": 28, "hitpoints": 30, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 24, "dslash": 20, "dcrush": 12, "dmagic": 5, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'That stinger has to hurt...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13477   # ti_giant_wasp_attack
block_anim = 13478    # ti_giant_wasp_defend
death_anim = 13479    # ti_giant_wasp_death
death_anim_ticks = 5

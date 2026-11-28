# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Experiment."""
template = "melee"
npc_ids = [1274, 1275]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 30, "hitpoints": 100, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = "One of Fenkenstrain's failed experiments."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1616    # waa_homo_arachnus_attack
block_anim = 1617     # waa_homo_arachnus_defend
death_anim = 1618     # waa_homo_arachnus_death
death_anim_ticks = 4

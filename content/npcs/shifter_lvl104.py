# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Shifter."""
template = "melee"
npc_ids = [1702, 1703]
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 110, "strength": 83, "defence": 83, "hitpoints": 83, "magic": 60, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Nippy little thing!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3901    # shifter_attack
block_anim = 3902     # shifter_defend
death_anim = 3903     # shifter_death
death_anim_ticks = 3

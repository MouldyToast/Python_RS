# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Slug Prince."""
template = "melee"
npc_ids = [4797]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 50, "strength": 50, "defence": 50, "hitpoints": 70, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 30, "dcrush": 30, "dmagic": 99, "dlight": 99, "dstandard": 99, "dheavy": 99}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A child of aquatic evil.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4829    # slug2_prince_attack
block_anim = 4831     # slug2_prince_defend
death_anim = 4830     # slug2_prince_death
death_anim_ticks = 3

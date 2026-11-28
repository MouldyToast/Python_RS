# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jal-ImKot."""
template = "melee"
npc_ids = [7697]
max_hit = 49                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 210, "strength": 290, "defence": 120, "hitpoints": 75, "magic": 120, "ranged": 220}   # wiki
bonuses = {"attbns": 0, "strbns": 40, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 65, "dslash": 65, "dcrush": 65, "dmagic": 30, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 81.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 7.5   # wiki
examine = 'Those are some powerful claws.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7597    # jalimkot_attack
block_anim = 7598     # jalimkot_defend
death_anim = 7599     # jalimkot_death
death_anim_ticks = 5

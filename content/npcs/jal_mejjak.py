# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jal-MejJak."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7708]
max_hit = 10                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'area of effect'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 100, "hitpoints": 75, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 75.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A lava born creature with healing powers.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2868    # dagannoth_water_creature_attack
block_anim = 2869     # dagannoth_water_creature_defend
death_anim = 2866     # dagannoth_water_creature_death
death_anim_ticks = 2
extra_anims = {'dagannoth_water_creature_spine_travel': 2875}   # db — review for spec use

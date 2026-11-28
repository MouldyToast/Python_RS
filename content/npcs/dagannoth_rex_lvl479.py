# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dagannoth Rex."""
template = "melee"
npc_ids = [12439]
max_hit = 26                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 255, "strength": 255, "defence": 255, "hitpoints": 1000, "magic": 0, "ranged": 255}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 255, "dslash": 255, "dcrush": 255, "dmagic": 10, "dlight": 255, "dstandard": 255, "dheavy": 255}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Bosses, Dagannoth', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'Firstborn of the legendary dagannoth kings.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2854    # dagannoth_meganoth_attack_mage
block_anim = 2852     # dagannoth_meganoth_defend
death_anim = 2856     # dagannoth_meganoth_death
death_anim_ticks = 4
extra_anims = {'dagannoth_meganoth_attack_melee': 2853, 'dagannoth_meganoth_attack_range': 2855}   # db — review for spec use

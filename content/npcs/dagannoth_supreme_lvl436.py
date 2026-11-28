# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dagannoth Supreme."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [12441]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 255, "strength": 255, "defence": 84, "hitpoints": 1000, "magic": 255, "ranged": 255}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 10, "dcrush": 10, "dmagic": 255, "dlight": 550, "dstandard": 550, "dheavy": 550}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Bosses, Dagannoth', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'The dagannoth king responsible for the death of the Bukalla.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2854    # dagannoth_meganoth_attack_mage
block_anim = 2852     # dagannoth_meganoth_defend
death_anim = 2856     # dagannoth_meganoth_death
death_anim_ticks = 4
extra_anims = {'dagannoth_meganoth_attack_melee': 2853, 'dagannoth_meganoth_attack_range': 2855}   # db — review for spec use

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dagannoth Prime — spell caster."""
template = "spell_caster"
npc_ids = [12442]
spell = "fire_wave"          # inferred: wiki max_hit=26        VERIFY
max_hit = 26                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 255, "strength": 255, "defence": 125, "hitpoints": 1000, "magic": 255, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 255, "dslash": 255, "dcrush": 255, "dmagic": 255, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Bosses, Dagannoth', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'A legendary dagannoth king, rumoured to fly on the North winds.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2854    # dagannoth_meganoth_attack_mage
block_anim = 2852     # dagannoth_meganoth_defend
death_anim = 2856     # dagannoth_meganoth_death
death_anim_ticks = 4
extra_anims = {'dagannoth_meganoth_attack_melee': 2853, 'dagannoth_meganoth_attack_range': 2855}   # db — review for spec use

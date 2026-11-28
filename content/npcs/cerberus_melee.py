# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Cerberus."""
# classification: wiki attack_style override ('stab')
template = "melee"
npc_ids = [13657]
max_hit = 29                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 300, "strength": 280, "defence": 150, "hitpoints": 750, "magic": 220, "ranged": 220}   # wiki
bonuses = {"attbns": 50, "strbns": 0, "amagic": 50, "mbns": 0, "arange": 50, "rngbns": 0, "dstab": 50, "dslash": 100, "dcrush": 25, "dmagic": 100, "dlight": 100, "dstandard": 100, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Hellhounds, Bosses', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A three-headed gigantic hound. Guardian of the River of Souls.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4490    # cerberus_attack_range
block_anim = 4489     # cerberus_defend
death_anim = 4495     # cerberus_death
death_anim_ticks = 2
extra_anims = {'cerberus_bite': 4491, 'cerberus_fire_breath': 4492, 'cerberus_special_attack_spray': 4493, 'cerberus_special_attack_flame': 4501}   # db — review for spec use

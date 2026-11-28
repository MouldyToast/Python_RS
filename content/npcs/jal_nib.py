# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jal-Nib."""
template = "melee"
npc_ids = [7691]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 15, "hitpoints": 10, "magic": 15, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -20, "dslash": -20, "dcrush": -20, "dmagic": -20, "dlight": -20, "dstandard": -20, "dheavy": -20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 10.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Small and aggravating, but cute.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7574    # jalnib_attack
block_anim = 7575     # jalnib_defend
death_anim = 7576     # jalnib_death
death_anim_ticks = 2

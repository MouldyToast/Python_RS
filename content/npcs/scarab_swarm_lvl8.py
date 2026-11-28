# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Scarab Swarm."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [11723]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'none'        # wiki
aggressive = False             # wiki
attributes = ['amascutnpc']                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 0, "hitpoints": 10, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -100, "dslash": -100, "dcrush": -100, "dmagic": -100, "dlight": -100, "dstandard": -100, "dheavy": -100}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A buzzing mass of angry scarabs.'   # wiki

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Yama."""
# classification: wiki attack_style override ('slash')
template = "melee"
npc_ids = [15555]
attack_rate = 4                # cache param_14
attack_style = 'slash'        # wiki
# max_hit above is first of wiki "44 (Melee), 60 (Meteor)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 50)   # wiki
stats = {"attack": 320, "strength": 350, "defence": 225, "hitpoints": 1000, "magic": 250, "ranged": 210}   # wiki
bonuses = {"attbns": 50, "strbns": 15, "amagic": 100, "mbns": 65, "arange": 100, "rngbns": 80, "dstab": 100, "dslash": 80, "dcrush": 333, "dmagic": 60, "dlight": 333, "dstandard": 200, "dheavy": 333}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A demon of quite obviously fathomable power. The vicious grin rarely leaves his face.'   # wiki

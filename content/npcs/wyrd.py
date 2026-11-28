# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Wyrd."""
# classification: wiki attack_style override ('crush')
template = "melee"
npc_ids = [16212]
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
# max_hit above is first of wiki "30 (melee), 78+ (explosion)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 250, "strength": 250, "defence": 180, "hitpoints": 1100, "magic": 250, "ranged": 250}   # wiki
bonuses = {"attbns": 80, "strbns": 10, "amagic": 80, "mbns": 10, "arange": 80, "rngbns": 10, "dstab": 30, "dslash": 30, "dcrush": 30, "dmagic": 30, "dlight": 150, "dstandard": 150, "dheavy": 150}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False, "poison_resistance": 200, "venom_resistance": 200}   # wiki
examine = 'What has Safalaan become...'   # wiki

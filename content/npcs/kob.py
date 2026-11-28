# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Kob."""
template = "melee"
npc_ids = [7107]
attack_rate = 5                # cache param_14
attack_style = 'slash'        # wiki
# max_hit above is first of wiki "57 (normal), 27 (Protect from Melee)" (multi-style)   VERIFY
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 20)   # wiki
stats = {"attack": 180, "strength": 175, "defence": 80, "hitpoints": 200, "magic": 0, "ranged": 0}   # wiki
bonuses = {"attbns": 200, "strbns": 135, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 60, "dslash": 85, "dcrush": 90, "dmagic": 200, "dlight": 200, "dstandard": 200, "dheavy": 200}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = -95.0   # wiki
examine = 'A high ranking troll.'   # wiki

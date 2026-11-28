# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Hopeless creature."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [1072, 1073, 1074]
attack_rate = 4                # wiki attack_speed
attack_style = 'stab, ranged'        # wiki
# max_hit above is first of wiki "5 (Melee), ? (Ranged)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 38, "strength": 36, "defence": 39, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A hopeless poor creature.'   # wiki

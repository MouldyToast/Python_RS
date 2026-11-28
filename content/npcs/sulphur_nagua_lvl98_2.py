# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Sulphur Nagua."""
template = "melee"
npc_ids = [12879]
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
# max_hit above is first of wiki "6-5,(11 total)" (multi-style)   VERIFY
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 90, "strength": 105, "defence": 40, "hitpoints": 100, "magic": 50, "ranged": 1}   # wiki
bonuses = {"attbns": 90, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 50, "dcrush": 10, "dmagic": 200, "dlight": 200, "dstandard": 200, "dheavy": 200}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 105.0, "category": 'Lesser Nagua', "masters": ['chaeldar', 'konar']}   # wiki
examine = 'Brittle, rocky skin hiding pockets of volatile explosive sulphur.'   # wiki

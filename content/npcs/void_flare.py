# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Void Flare."""
template = "melee"
npc_ids = [14179]
attack_rate = 4                # wiki attack_speed
attack_style = 'melee'        # wiki
# max_hit above is first of wiki "45 (Phase 1-2), 25 (Phase 3)" (multi-style)   VERIFY
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 100, "hitpoints": 140, "magic": 200, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = "An explosive demonic spell churns inside it. It looks like it's about to burst!"   # wiki

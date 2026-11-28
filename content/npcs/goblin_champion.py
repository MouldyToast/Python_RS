# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Goblin Champion — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [3353]
spell = "water_strike"          # inferred: wiki max_hit=4        VERIFY
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 14, "hitpoints": 32, "magic": 26, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Champion of the goblins.'   # wiki

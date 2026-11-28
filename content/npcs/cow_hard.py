# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Cow (hard)."""
template = "melee"
npc_ids = [6340]
max_hit = 16                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 200, "strength": 200, "defence": 1, "hitpoints": 160, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": -15, "strbns": -15, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -21, "dslash": -21, "dcrush": -21, "dmagic": -21, "dlight": -21, "dstandard": -21, "dheavy": -21}   # wiki (cache params win at runtime until file-first refactor)
examine = 'How did this get in here?'   # wiki

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}

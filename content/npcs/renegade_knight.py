# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Renegade Knight."""
template = "melee"
npc_ids = [3517]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 28, "strength": 28, "defence": 28, "hitpoints": 48, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 20, "strbns": 16, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 99, "dslash": 82, "dcrush": 62, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = "He isn't very friendly."   # wiki

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}

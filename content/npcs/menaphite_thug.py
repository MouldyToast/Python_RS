# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Menaphite Thug."""
template = "melee"
npc_ids = [3549, 3550]
max_hit = 7                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 5                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 60, "strength": 50, "defence": 20, "hitpoints": 60, "magic": 0, "ranged": 0}   # wiki
bonuses = {"attbns": 4, "strbns": 9, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 9, "dslash": 8, "dcrush": 10, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Menaphite thug.'   # wiki

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}

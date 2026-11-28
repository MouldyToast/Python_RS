# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Palmer."""
template = "melee"
npc_ids = [3869]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 27, "strength": 31, "defence": 25, "hitpoints": 50, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Nice beard.'   # wiki

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}

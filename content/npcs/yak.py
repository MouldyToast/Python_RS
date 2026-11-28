# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Yak."""
template = "melee"
npc_ids = [5816]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 5                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 20, "strength": 10, "defence": 1, "hitpoints": 50, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A hairy, smelly, grazing animal.'   # wiki

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.yak_hide"},   # wiki
        {"obj": "obj.yak_hair"},   # wiki
        {"obj": "obj.yak_meat_raw"},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Undead cow."""
template = "melee"
npc_ids = [2992]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 5                   # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 8, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": -15, "strbns": -15, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -21, "dslash": -21, "dcrush": -21, "dmagic": -21, "dlight": -21, "dstandard": -21, "dheavy": -21}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 8.0, "category": 'Cows, Zombies', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = "It's an undead cow."   # wiki

drops = {
    "always": [
        {"obj": "obj.cow_hide"},   # wiki
        # {"obj": None},  # VERIFY unresolved: wiki name 'Raw beef (undead)'
        {"obj": "obj.bones"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.rag_undead_cow_bone", "num": 1, "den": 4},   # wiki
    ],
}

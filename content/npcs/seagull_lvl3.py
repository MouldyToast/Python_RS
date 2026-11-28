# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Seagull."""
template = "melee"
npc_ids = [1339, 9609, 14938]
max_hit = 0                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 20)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 10, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": -47, "strbns": -42, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -42, "dslash": -42, "dcrush": -42, "dmagic": -42, "dlight": -42, "dstandard": -42, "dheavy": -42}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 5.0, "category": 'Birds', "masters": ['turael', 'spria']}   # wiki
examine = 'Smells of rotten fish.'   # wiki

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.rag_seagull_bone", "num": 1, "den": 4},   # wiki
    ],
}

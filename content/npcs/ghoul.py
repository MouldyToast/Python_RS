# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ghoul."""
template = "melee"
npc_ids = [289]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 35                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 30, "strength": 40, "defence": 30, "hitpoints": 50, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 50.0, "category": 'Ghouls', "masters": ['mazchna', 'vannaka']}   # wiki
examine = "It's totally savage."   # wiki

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.rag_ghoul_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.champions_challenge_ghoul", "num": 1, "den": 5000},   # wiki
    ],
}

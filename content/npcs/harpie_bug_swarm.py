# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Harpie Bug Swarm."""
template = "melee"
npc_ids = [464]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 25                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 54, "strength": 46, "defence": 32, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 5, "dcrush": 10, "dmagic": 5, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 25.0, "category": 'Harpie Bug Swarms', "masters": ['vannaka']}   # wiki
examine = 'A swarm of bugs.'   # wiki

drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_axe", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.steel_full_helm", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.staff_of_fire", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mithril_chainbody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.steel_armoured_boots", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.firerune", "weight": 20, "count": 30},   # wiki
            {"obj": "obj.firerune", "weight": 8, "count": 60},   # wiki
            {"obj": "obj.chaosrune", "weight": 5, "count": 15},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.coins", "weight": 25, "count": 40},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 160},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 230},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 30},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 490},   # wiki
            {"obj": "obj.gold_ore", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.jug_wine", "weight": 2, "count": 1},   # wiki
            {"shared": "gem", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 128, "clue": "medium"},   # wiki
    ],
}

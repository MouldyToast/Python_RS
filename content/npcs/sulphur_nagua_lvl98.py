# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Sulphur Nagua."""
template = "melee"
npc_ids = [13033]
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 15)   # wiki
stats = {"attack": 90, "strength": 105, "defence": 40, "hitpoints": 100, "magic": 50, "ranged": 1}   # wiki
bonuses = {"attbns": 90, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 50, "dcrush": 10, "dmagic": 200, "dlight": 200, "dstandard": 200, "dheavy": 200}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 105.0, "category": 'Lesser Nagua', "masters": ['chaeldar', 'konar']}   # wiki
xp_bonus = 5.0   # wiki
examine = 'Brittle, rocky skin hiding pockets of volatile explosive sulphur.'   # wiki

drops = {
    "pre_roll": [
        {"obj": "obj.sulphur_blades", "num": 1, "den": 450},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.chaosrune", "weight": 4, "count": "40..60"},   # wiki
            {"obj": "obj.deathrune", "weight": 1, "count": "40..60"},   # wiki
            {"obj": "obj.firerune", "weight": 26, "count": "10..40"},   # wiki
            {"obj": "obj.firerune", "weight": 1, "count": "40..60"},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": "5..10"},   # wiki
            {"obj": "obj.sulphurous_essence", "weight": 4, "count": "6..10"},   # wiki
            {"obj": "obj.cert_coal", "weight": 13, "count": "5..10", "noted": True},   # wiki
            {"obj": "obj.coal", "weight": 21, "count": 1},   # wiki
            {"obj": "obj.cert_copper_ore", "weight": 3, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_iron_ore", "weight": 27, "count": "5..10", "noted": True},   # wiki
            {"obj": "obj.cert_silver_ore", "weight": 12, "count": "5..10", "noted": True},   # wiki
            {"obj": "obj.cert_tin_ore", "weight": 5, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_mithril_ore", "weight": 1, "count": "5..10", "noted": True},   # wiki
            {"shared": "gem", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 256},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

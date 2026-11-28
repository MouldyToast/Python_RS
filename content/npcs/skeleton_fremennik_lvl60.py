# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Skeleton fremennik."""
template = "melee"
npc_ids = [4497, 4498, 4499]
max_hit = 8                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'slash'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 72, "strength": 54, "defence": 40, "hitpoints": 40, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 8, "strbns": 13, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 14, "dslash": 18, "dcrush": 15, "dmagic": -4, "dlight": 15, "dstandard": 15, "dheavy": 15}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 40.0, "category": 'Skeletons', "masters": ['turael', 'spria', 'mazchna', 'vannaka']}   # wiki
examine = 'He seems a little underweight.'   # wiki

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        # {"obj": None},  # VERIFY unresolved: wiki name "Key (Olaf's Quest)"
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.black_axe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_med_helm", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.steel_sword", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.mithril_scimitar", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 3, "count": 60},   # wiki
            {"obj": "obj.chaosrune", "weight": 3, "count": 9},   # wiki
            {"obj": "obj.lawrune", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.mithril_arrow", "weight": 2, "count": 8},   # wiki
            {"obj": "obj.waterrune", "weight": 3, "count": 20},   # wiki
            {"obj": "obj.cosmicrune", "weight": 1, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 23, "count": 20},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 50},   # wiki
            {"obj": "obj.coins", "weight": 25, "count": 80},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 90},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 185},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 200},   # wiki
            {"obj": "obj.mithril_bar", "weight": 5, "count": 1},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Troll general."""
template = "melee"
npc_ids = [4120, 4121, 4122]
max_hit = 38                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'slash'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 20)   # wiki
stats = {"attack": 70, "strength": 140, "defence": 40, "hitpoints": 140, "magic": 0, "ranged": 0}   # wiki
bonuses = {"attbns": 60, "strbns": 100, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 35, "dslash": 60, "dcrush": 35, "dmagic": 200, "dlight": 200, "dstandard": 120, "dheavy": 200}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 150.5, "category": 'Trolls', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 7.5   # wiki
examine = 'One of the troll generals.'   # wiki

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
        # {"obj": None},  # VERIFY unresolved: wiki name 'Prison key (Troll Stronghold)'
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_platebody", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.black_warhammer", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.steel_warhammer", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamant_axe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_sq_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.granite_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_platebody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_warhammer", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.earthrune", "weight": 8, "count": 80},   # wiki
            {"obj": "obj.naturerune", "weight": 5, "count": 16},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 4},   # wiki
            {"obj": "obj.earthrune", "weight": 1, "count": 65},   # wiki
            {"obj": "obj.earthrune", "weight": 1, "count": 25},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 40},   # wiki
            {"obj": "obj.coins", "weight": 25, "count": 135},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 190},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 20},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 420},   # wiki
            {"obj": "obj.cert_coal", "weight": 3, "count": 6, "noted": True},   # wiki
            {"obj": "obj.cert_raw_tuna", "weight": 2, "count": 4, "noted": True},   # wiki
            {"shared": "herb", "weight": 15},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_troll_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.arceuus_corpse_troll", "num": 1, "den": 28},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

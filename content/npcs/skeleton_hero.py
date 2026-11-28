# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Skeleton hero."""
template = "melee"
npc_ids = [1537]
max_hit = 18                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 145, "strength": 134, "defence": 110, "hitpoints": 114, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 9, "strbns": 15, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 3, "dcrush": 2, "dmagic": -3, "dlight": 2, "dstandard": 2, "dheavy": 2}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 124.0, "category": 'Skeletons', "masters": ['turael', 'spria', 'mazchna', 'vannaka']}   # wiki
examine = 'An opponent from the grave. He seems unimpressed by your bone rummaging.'   # wiki

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.iron_kiteshield", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.iron_plateskirt", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.brut_steel_spear", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.steel_longsword", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.yew_shortbow", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.steel_knife", "weight": 3, "count": 10},   # wiki
            {"obj": "obj.steel_mace", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_scimitar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_dart", "weight": 1, "count": 10},   # wiki
            {"obj": "obj.steel_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.steel_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_sq_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_battleaxe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_scimitar", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.battlestaff", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.deathrune", "weight": 5, "count": 5},   # wiki
            {"obj": "obj.bloodrune", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.steel_arrow", "weight": 3, "count": 20},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_silver", "weight": 3, "count": 5},   # wiki
            {"obj": "obj.adamant_arrow", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.yew_logs", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.cert_steel_bar", "weight": 5, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_silver_bar", "weight": 5, "count": 3, "noted": True},   # wiki
            {"obj": "obj.gold_bar", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.adamantite_bar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.gold_ore", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 142},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 106},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 106},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 323},   # wiki
            {"obj": "obj.brut_document_0", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.brutal_2dose1strength", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.xbows_grapple_tip_bolt_mithril", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.sapphire_ring", "weight": 2, "count": 1},   # wiki
            {"shared": "herb", "weight": 5},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 128, "clue": "medium"},   # wiki
        {"obj": "obj.champions_challenge_skeleton", "num": 1, "den": 5000},   # wiki
    ],
}

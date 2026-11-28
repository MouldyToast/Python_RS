# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Chaos Fanatic."""
template = "ranged"
npc_ids = [6619]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 2                # cache param_14
attack_style = 'ranged magic'        # wiki
respawn = 15                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 220, "hitpoints": 225, "magic": 200, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 75, "rngbns": -20, "dstab": 260, "dslash": 260, "dcrush": 250, "dmagic": 280, "dlight": 80, "dstandard": 50, "dheavy": 80}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 253.0, "category": 'Bosses', "masters": ['krystilia', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 12.5   # wiki
examine = 'Someone should get out of the lab once in a while...'   # wiki

# drops VERIFY (scraper): main weights sum 133 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "pre_roll": [
        {"obj": "obj.odium_shard1", "num": 1, "den": 256},   # wiki
        {"obj": "obj.malediction_shard1", "num": 1, "den": 256},   # wiki
    ],
    "main": {
        "total": 133,
        "entries": [
            {"obj": "obj.cert_battlestaff", "weight": 5, "count": 5, "noted": True},   # wiki
            {"obj": "obj.splitbark_body", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.splitbark_legs", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.zamrobetop", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.zamrobebottom", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.staff_of_zaros", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.firerune", "weight": 4, "count": 250},   # wiki
            {"obj": "obj.smokerune", "weight": 4, "count": 30},   # wiki
            {"obj": "obj.chaosrune", "weight": 4, "count": 175},   # wiki
            {"obj": "obj.bloodrune", "weight": 4, "count": 50},   # wiki
            {"obj": "obj.monkfish", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.shark", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.4doseprayerrestore", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.cert_anchovie_pizza", "weight": 4, "count": 8, "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 18, "count": "499..3998"},   # wiki
            {"obj": "obj.cert_unidentified_lantadyme", "weight": 8, "count": 4, "noted": True},   # wiki
            {"obj": "obj.ring_of_life", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.chaos_talisman", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.cert_wine_of_zamorak", "weight": 6, "count": 10, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_emerald", "weight": 5, "count": 6, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_sapphire", "weight": 5, "count": 4, "noted": True},   # wiki
            {"obj": "obj.sinister_key", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 2, "count": 250, "noted": True},   # wiki
            {"shared": "rareDrop", "weight": 4},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.chaoselepet", "num": 1, "den": 1000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Deranged archaeologist."""
template = "ranged"
npc_ids = [7806]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 3                # cache param_14
attack_style = 'ranged, crush'        # wiki
# max_hit above is first of wiki "25 (melee), 25 (range), 56 (special direct hit), 18+ (special indirect hit)" (multi-style)   VERIFY
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 280, "strength": 160, "defence": 280, "hitpoints": 200, "magic": 1, "ranged": 320}   # wiki
bonuses = {"attbns": 280, "strbns": 30, "amagic": 0, "mbns": 0, "arange": 90, "rngbns": -10, "dstab": 20, "dslash": 20, "dcrush": 50, "dmagic": 300, "dlight": 300, "dstandard": 300, "dheavy": 300}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 275.0, "category": 'Bosses', "masters": ['konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 37.5   # wiki
examine = "He's seen things that people wouldn't believe."   # wiki

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 131,
        "entries": [
            {"obj": "obj.steel_ring", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.black_dragonhide_body", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_2h_sword", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_sword", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.waterrune", "weight": 6, "count": 100},   # wiki
            {"obj": "obj.mudrune", "weight": 6, "count": 40},   # wiki
            {"obj": "obj.rune_knife", "weight": 6, "count": 25},   # wiki
            {"obj": "obj.dragon_arrow", "weight": 1, "count": 60},   # wiki
            {"obj": "obj.mcannonball", "weight": 4, "count": 80},   # wiki
            {"obj": "obj.cert_unidentified_dwarf_weed", "weight": 8, "count": 4, "noted": True},   # wiki
            {"obj": "obj.cert_white_berries", "weight": 7, "count": 10, "noted": True},   # wiki
            {"obj": "obj.xbows_crossbow_limbs_runite", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.cert_dragonhide_black", "weight": 5, "count": 8, "noted": True},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 6, "count": 10, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 5, "count": 5, "noted": True},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "weight": 6, "count": 6},   # wiki
            {"obj": "obj.anchovie_pizza", "weight": 4, "count": 2},   # wiki
            {"obj": "obj.3doseprayerrestore", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.potato_cheese", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.shark", "weight": 8, "count": 2},   # wiki
            {"obj": "obj.crystal_key", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.dorgesh_construction_bone", "weight": 2, "count": 1},   # wiki
            {"shared": "rareDrop", "weight": 6},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 200, "clue": "elite"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

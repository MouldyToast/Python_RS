# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Crazy archaeologist."""
template = "ranged"
npc_ids = [6618]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 3                # cache param_14
attack_style = 'ranged, crush'        # wiki
# max_hit above is first of wiki "14 (standard), 24 (special)" (multi-style)   VERIFY
respawn = 15                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 160, "strength": 90, "defence": 240, "hitpoints": 225, "magic": 1, "ranged": 180}   # wiki
bonuses = {"attbns": 250, "strbns": 25, "amagic": 0, "mbns": 0, "arange": 75, "rngbns": -15, "dstab": 5, "dslash": 5, "dcrush": 30, "dmagic": 250, "dlight": 250, "dstandard": 250, "dheavy": 250}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 275.0, "category": 'Bosses', "masters": ['krystilia', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 25.0   # wiki
examine = 'When academics go bad...'   # wiki

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "pre_roll": [
        {"obj": "obj.odium_shard2", "num": 1, "den": 256},   # wiki
        {"obj": "obj.malediction_shard2", "num": 1, "den": 256},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.amulet_of_power", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.xbows_crossbow_runite", "weight": 5, "count": 2},   # wiki
            {"obj": "obj.red_dragonhide_body", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_knife", "weight": 4, "count": 10},   # wiki
            {"obj": "obj.mudrune", "weight": 4, "count": 30},   # wiki
            {"obj": "obj.mcannonball", "weight": 4, "count": 150},   # wiki
            {"obj": "obj.dragon_arrow", "weight": 1, "count": 75},   # wiki
            {"obj": "obj.shark", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.potato_cheese", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.4doseprayerrestore", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.cert_anchovie_pizza", "weight": 4, "count": 8, "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 18, "count": "499..3998"},   # wiki
            {"obj": "obj.cert_unidentified_dwarf_weed", "weight": 8, "count": 4, "noted": True},   # wiki
            {"obj": "obj.cert_white_berries", "weight": 6, "count": 10, "noted": True},   # wiki
            {"obj": "obj.cert_silver_ore", "weight": 6, "count": 40, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_emerald", "weight": 5, "count": 6, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_sapphire", "weight": 5, "count": 4, "noted": True},   # wiki
            {"obj": "obj.cert_dragonhide_red", "weight": 5, "count": 10, "noted": True},   # wiki
            {"obj": "obj.digsitesword", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.muddy_key", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "weight": 4, "count": 12},   # wiki
            {"obj": "obj.dorgesh_construction_bone", "weight": 2, "count": 1},   # wiki
            {"shared": "rareDrop", "weight": 4},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.fedora", "num": 1, "den": 128},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

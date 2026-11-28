# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Skeletal Wyvern."""
template = "wyvern"
npc_ids = [465, 466, 467, 468]
attack_rate = 6                # cache param_14
attack_style = 'ranged, slash, icy breath'        # wiki
# max_hit above is first of wiki "13 (Ranged), 13 (Melee), 50+ (Icy breath)" (multi-style)   VERIFY
respawn = 15                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 25)   # wiki
stats = {"attack": 125, "strength": 116, "defence": 120, "hitpoints": 200, "magic": 125, "ranged": 120}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 140, "dslash": 90, "dcrush": 90, "dmagic": 80, "dlight": 140, "dstandard": 140, "dheavy": 140}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 210.0, "category": 'Skeletal Wyverns', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 5.0   # wiki
examine = 'A very dangerous pile of animated wyvern bones.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2985    # wyvern_skeleton_bite
block_anim = 2983     # wyvern_skeleton_block
death_anim = 2987     # wyvern_skeleton_death
death_anim_ticks = 2
extra_anims = {'wyvern_skeleton_ice_breath': 2988, 'wyvern_skeleton_travel_breath': 2992}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.wyvern_bones"},   # cache param_46 (= wiki)
    ],
    "pre_roll": [
        {"obj": "obj.granite_legs", "num": 1, "den": 512},   # wiki
        {"obj": "obj.dragon_platelegs", "num": 1, "den": 512},   # wiki
        {"obj": "obj.dragon_plateskirt", "num": 1, "den": 512},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.earth_battlestaff", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.cert_battlestaff", "weight": 3, "count": 10, "noted": True},   # wiki
            {"obj": "obj.rune_axe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_warhammer", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 6, "count": 225},   # wiki
            {"obj": "obj.rune_arrow", "weight": 5, "count": 36},   # wiki
            {"obj": "obj.waterrune", "weight": 4, "count": 150},   # wiki
            {"obj": "obj.chaosrune", "weight": 4, "count": 80},   # wiki
            {"obj": "obj.lawrune", "weight": 4, "count": 45},   # wiki
            {"obj": "obj.deathrune", "weight": 4, "count": 40},   # wiki
            {"obj": "obj.bloodrune", "weight": 4, "count": 25},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_adamantite", "weight": 3, "count": "75..99"},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite", "weight": 3, "count": "35..44"},   # wiki
            {"obj": "obj.soulrune", "weight": 1, "count": 20},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 8, "count": 250, "noted": True},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 6, "count": 35, "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 6, "count": 10, "noted": True},   # wiki
            {"obj": "obj.cert_iron_ore", "weight": 3, "count": 200, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_ruby", "weight": 2, "count": 10, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 2, "count": 5, "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": 300},   # wiki
            {"obj": "obj.lobster", "weight": 8, "count": 6},   # wiki
            {"obj": "obj.4doseprayerrestore", "weight": 7, "count": 2},   # wiki
            {"obj": "obj.cert_stafforb", "weight": 2, "count": 75, "noted": True},   # wiki
            {"obj": "obj.xbows_crossbow_unstrung_runite", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.snapdragon_seed", "weight": 2, "count": 1},   # wiki
            {"shared": "herb", "weight": 7, "count": "1..3"},   # wiki
            {"shared": "rareDrop", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 350, "clue": "elite"},   # wiki
        {"obj": "obj.dragonfire_visage", "num": 1, "den": 10000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

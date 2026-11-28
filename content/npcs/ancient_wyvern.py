# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ancient Wyvern."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7795]
attack_rate = 5                # cache param_14
attack_style = 'slash, typeless magic, icy breath'        # wiki
# max_hit above is first of wiki "10 (Magic), 16 (Melee), 44 (Icy breath), 10 (Icy breath with Elemental shield equipped)" (multi-style)   VERIFY
respawn = 15                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 35)   # wiki
stats = {"attack": 150, "strength": 150, "defence": 150, "hitpoints": 300, "magic": 90, "ranged": 90}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 70, "dcrush": 70, "dmagic": 170, "dlight": 120, "dstandard": 120, "dheavy": 90}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 315.0, "category": 'Fossil Island Wyverns', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 5.0   # wiki
examine = 'Looks old enough to be fossilised.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7658    # fossil_npc_wyvern_flight_bite
block_anim = 7659     # fossil_npc_wyvern_flight_defend
death_anim = 7652     # fossil_npc_wyvern_flight_death
death_anim_ticks = 4
extra_anims = {'fossil_npc_wyvern_flight_claw': 7651, 'fossil_npc_wyvern_flight_breath': 7653, 'fossil_npc_wyvern_flight_fire': 7657}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.wyvern_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 132,
        "entries": [
            {"obj": "obj.air_battlestaff", "weight": 4, "count": 2},   # wiki
            {"obj": "obj.mystic_air_staff", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_pickaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.cert_battlestaff", "weight": 4, "count": 6, "noted": True},   # wiki
            {"obj": "obj.adamant_arrow", "weight": 3, "count": "50..76"},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": "37..43"},   # wiki
            {"obj": "obj.deathrune", "weight": 4, "count": "47..53"},   # wiki
            {"obj": "obj.bloodrune", "weight": 4, "count": "27..33"},   # wiki
            {"obj": "obj.rune_arrow", "weight": 3, "count": "25..50"},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite", "weight": 1, "count": "30..60"},   # wiki
            {"obj": "obj.cert_unidentified_cadantine", "weight": 2, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_dwarf_weed", "weight": 2, "count": 3, "noted": True},   # wiki
            {"obj": "obj.unidentified_torstol", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.unidentified_ranarr", "weight": 4, "count": "2..4"},   # wiki
            {"obj": "obj.seaweed_seed", "weight": 2, "count": "16..24"},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 1, "count": "2..3"},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 6, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 5, "count": 20, "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 3, "count": "2..3", "noted": True},   # wiki
            {"obj": "obj.cert_diamond", "weight": 3, "count": "3..5", "noted": True},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "weight": 4, "count": "10..15"},   # wiki
            {"obj": "obj.fossil_volcanic_ash", "weight": 6, "count": "80..120"},   # wiki
            {"obj": "obj.cert_mahogany_logs", "weight": 5, "count": "25..30", "noted": True},   # wiki
            {"obj": "obj.shark", "weight": 8, "count": 5},   # wiki
            {"obj": "obj.2dose2combat", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.4dose2restore", "weight": 8, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": "2000..6000"},   # wiki
            {"obj": "obj.xbows_crossbow_unstrung_runite", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.cert_bucket_supercompost", "weight": 3, "count": "7..10", "noted": True},   # wiki
            {"shared": "rareDrop", "weight": 2},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.granite_longsword", "num": 1, "den": 600},   # wiki
            {"obj": "obj.granite_boots", "num": 1, "den": 600},   # wiki
            {"obj": "obj.cert_unidentified_kwuarm", "num": 5, "den": 264, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_lantadyme", "num": 3, "den": 264, "count": 3, "noted": True},   # wiki
            {"obj": "obj.magic_tree_seed", "num": 1, "den": 198},   # wiki
            {"obj": "obj.yew_seed", "num": 3, "den": 198},   # wiki
            {"obj": "obj.mahogany_seed", "num": 1, "den": 99},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 350, "clue": "elite"},   # wiki
        {"obj": "obj.wyvern_visage", "num": 1, "den": 10000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

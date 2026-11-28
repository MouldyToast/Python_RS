# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty gargoyle."""
template = "ranged"
npc_ids = [12578, 12579]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'slash, ranged, magic (special)'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 230, "strength": 250, "defence": 190, "hitpoints": 270, "magic": 1, "ranged": 220}   # wiki
slayer = {"category": 'Gargoyles', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 2.5   # wiki
examine = 'Am I losing my marbles?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7811    # gargoyle_marble_attack
block_anim = 7814     # gargoyle_marble_defend
death_anim = 7812     # gargoyle_marble_death
death_anim_ticks = 2
extra_anims = {'gargoyle_marble_death_smash': 7813, 'gargoyle_marble_attack_ranged': 7815}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (hard)' (conditional — see wiki raritynotes)
drops = {
    "pre_roll": [
        {"obj": "obj.granite_maul", "num": 1, "den": 256},   # wiki
        {"obj": "obj.mystic_robe_top_dark", "num": 1, "den": 512},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.adamant_platelegs", "weight": 4, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_2h_sword", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_armoured_boots", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_platelegs", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.firerune", "weight": 10, "count": 75, "rolls": 9},   # wiki
            {"obj": "obj.chaosrune", "weight": 8, "count": 30, "rolls": 9},   # wiki
            {"obj": "obj.firerune", "weight": 6, "count": 150, "rolls": 9},   # wiki
            {"obj": "obj.deathrune", "weight": 5, "count": 15, "rolls": 9},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 10, "count": "10..20", "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 6, "count": 150, "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.cert_steel_bar", "weight": 6, "count": 15, "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.cert_gold_bar", "weight": 3, "count": "10..15", "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.cert_mithril_bar", "weight": 2, "count": 15, "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.runite_ore", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 28, "count": "400..800", "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": "500..1000", "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 10000, "rolls": 9},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.cert_raw_lobster", "num": 5, "den": 315, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_snape_grass", "num": 10, "den": 315, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.irit_seed", "num": 10, "den": 315, "count": "10..15"},   # wiki
            {"obj": "obj.cert_unicorn_horn", "num": 5, "den": 315, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_limpwurt_root", "num": 10, "den": 315, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_yew_logs", "num": 15, "den": 315, "count": "70..90", "noted": True},   # wiki
            {"obj": "obj.cert_raw_monkfish", "num": 15, "den": 315, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_white_berries", "num": 20, "den": 315, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.kwuarm_seed", "num": 30, "den": 315, "count": "8..15"},   # wiki
            {"obj": "obj.ranarr_seed", "num": 30, "den": 315, "count": "8..15"},   # wiki
            {"obj": "obj.cert_blue_dragon_scale", "num": 25, "den": 315, "count": "20..40", "noted": True},   # wiki
            {"obj": "obj.cert_raw_shark", "num": 20, "den": 315, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_red_spiders_eggs", "num": 25, "den": 315, "count": "40..60", "noted": True},   # wiki
            {"obj": "obj.cert_magic_logs", "num": 35, "den": 315, "count": "30..50", "noted": True},   # wiki
            {"obj": "obj.cert_wine_of_zamorak", "num": 30, "den": 315, "count": "30..50", "noted": True},   # wiki
            {"obj": "obj.dwarf_weed_seed", "num": 30, "den": 315, "count": "5..8"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.slayer_roof_key", "num": 1, "den": 150},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

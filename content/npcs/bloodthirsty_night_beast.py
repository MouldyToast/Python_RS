# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty Night beast."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [12580]
max_hit = 44                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, magic'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 405, "strength": 435, "defence": 220, "hitpoints": 825, "magic": 450, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 75, "dslash": 80, "dcrush": 200, "dmagic": 190, "dlight": 200, "dstandard": 200, "dheavy": 200}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 10312.4, "category": 'Dark Beasts', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 25.0   # wiki
examine = "I don't want to ever visit that darker dimension..."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2731    # dark_beast_update_attack
block_anim = 2732     # dark_beast_update_defend
death_anim = 2733     # dark_beast_update_death
death_anim_ticks = 7

# drops VERIFY (scraper): shared herb: unparseable access rate ''
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (hard)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.prif_crystal_shard"},   # wiki  VERIFY: cache param_46=big_bones
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.black_battleaxe", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_sq_shield", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_2h_sword", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.deathrune", "weight": 8, "count": 20, "rolls": 9},   # wiki
            {"obj": "obj.chaosrune", "weight": 7, "count": 30, "rolls": 9},   # wiki
            {"obj": "obj.bloodrune", "weight": 4, "count": 15, "rolls": 9},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 2, "count": 3, "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 1, "count": 5, "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 1, "count": 1, "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 40, "count": 152, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 64, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 95, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 220, "rolls": 9},   # wiki
            {"obj": "obj.shark", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.shark", "weight": 1, "count": 2, "rolls": 9},   # wiki
            {"obj": "obj.death_talisman", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"shared": "herb", "weight": 24, "count": "1..2"},   # wiki
            {"shared": "rareSeed", "weight": 4},   # wiki
            {"shared": "rareDrop", "weight": 3},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.cert_raw_lobster", "num": 5, "den": 435, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_snape_grass", "num": 10, "den": 435, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.irit_seed", "num": 10, "den": 435, "count": "10..15"},   # wiki
            {"obj": "obj.cert_unicorn_horn", "num": 5, "den": 435, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_limpwurt_root", "num": 10, "den": 435, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_yew_logs", "num": 15, "den": 435, "count": "70..90", "noted": True},   # wiki
            {"obj": "obj.cert_raw_monkfish", "num": 15, "den": 435, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_white_berries", "num": 20, "den": 435, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.kwuarm_seed", "num": 30, "den": 435, "count": "8..15"},   # wiki
            {"obj": "obj.ranarr_seed", "num": 30, "den": 435, "count": "8..15"},   # wiki
            {"obj": "obj.cert_blue_dragon_scale", "num": 25, "den": 435, "count": "20..40", "noted": True},   # wiki
            {"obj": "obj.cert_raw_shark", "num": 20, "den": 435, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_red_spiders_eggs", "num": 25, "den": 435, "count": "40..60", "noted": True},   # wiki
            {"obj": "obj.cert_magic_logs", "num": 35, "den": 435, "count": "30..50", "noted": True},   # wiki
            {"obj": "obj.cert_wine_of_zamorak", "num": 30, "den": 435, "count": "30..50", "noted": True},   # wiki
            {"obj": "obj.dwarf_weed_seed", "num": 40, "den": 435, "count": "5..8"},   # wiki
            {"obj": "obj.snapdragon_seed", "num": 40, "den": 435, "count": "5..8"},   # wiki
            {"obj": "obj.cert_raw_mantaray", "num": 30, "den": 435, "count": "40..60", "noted": True},   # wiki
            {"obj": "obj.toadflax_seed", "num": 40, "den": 435, "count": "5..8"},   # wiki
            {"obj": "obj.darkbow", "num": 1, "den": 512, "rolls": 9},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 120, "clue": "elite"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

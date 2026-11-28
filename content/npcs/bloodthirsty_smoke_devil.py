# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty smoke devil."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [12577]
max_hit = 35                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'magical ranged'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 360, "strength": 345, "defence": 390, "hitpoints": 360, "magic": 1, "ranged": 420}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 850, "dlight": 80, "dstandard": 80, "dheavy": 80}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 3600.0, "category": 'Smoke Devils', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "I don't think he is good for my lungs."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3847    # lore_dust_devil_attack
block_anim = 3848     # lore_dust_devil_defend
death_anim = 3849     # lore_dust_devil_death
death_anim_ticks = 5
extra_anims = {'lore_dust_devil_npc_cloud_spotanim': 3857, 'lore_dust_devil_attack_special_01': 11854, 'lore_dust_devil_attack_special_02': 11855}   # db — review for spec use

# drops VERIFY (scraper): shared herb: unparseable access rate ''
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (hard)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (elite)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.adamant_battleaxe", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_dagger", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.air_battlestaff", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.black_dragon_vambraces", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.fire_battlestaff", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.mithril_plateskirt", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.red_dragonhide_body", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.smokerune", "weight": 11, "count": 15, "rolls": 9},   # wiki
            {"obj": "obj.smokerune", "weight": 5, "count": 40, "rolls": 9},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite", "weight": 5, "count": 15, "rolls": 9},   # wiki
            {"obj": "obj.firerune", "weight": 4, "count": 37, "rolls": 9},   # wiki
            {"obj": "obj.airrune", "weight": 4, "count": 37, "rolls": 9},   # wiki
            {"obj": "obj.soulrune", "weight": 4, "count": 10, "rolls": 9},   # wiki
            {"obj": "obj.firerune", "weight": 2, "count": 150, "rolls": 9},   # wiki
            {"obj": "obj.rune_arrow", "weight": 2, "count": 24, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": 750, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 80, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 300, "rolls": 9},   # wiki
            {"obj": "obj.shark", "weight": 6, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.steel_bar", "weight": 3, "count": 2, "rolls": 9},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 3, "count": 5, "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.cert_coal", "weight": 3, "count": 15, "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.adamantite_bar", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.xbows_crossbow_string", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.ugthanki_kebab", "weight": 2, "count": 3, "rolls": 9},   # wiki
            {"shared": "herb", "weight": 18, "count": "1..2"},   # wiki
            {"shared": "rareDrop", "weight": 4},   # wiki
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
            {"obj": "obj.occult_necklace", "num": 1, "den": 512, "rolls": 9},   # wiki
            {"obj": "obj.dragon_chainbody", "num": 1, "den": 32768, "rolls": 9},   # wiki
        ],
    },
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

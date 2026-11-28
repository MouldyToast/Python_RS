# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Waterfiend."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [2916, 2917]
max_hit = 11                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic, magical ranged'        # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("earth", 100)   # wiki
stats = {"attack": 0, "strength": 0, "defence": 128, "hitpoints": 128, "magic": 105, "ranged": 105}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 100, "dslash": 100, "dcrush": 10, "dmagic": 100, "dlight": 100, "dstandard": 100, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 128.0, "category": 'Waterfiends', "masters": ['konar', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A fiendish embodiment of water.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1582    # pyrefiend_attack
block_anim = 1581     # pyrefiend_defend
death_anim = 1580     # pyrefiend_death
death_anim_ticks = 2

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Reward casket (elite)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.waterrune"},   # cache param_46 (= wiki)
        {"obj": "obj.fiendish_ashes"},   # wiki  VERIFY: cache param_46=waterrune
    ],
    "pre_roll": [
        {"obj": "obj.mist_battlestaff", "num": 1, "den": 3000},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.staff_of_water", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.adamant_chainbody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamnt_warhammer", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.water_battlestaff", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.mystic_water_staff", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.blue_dragon_vambraces", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_mithril_tipped_sapphire", "weight": 5, "count": 15},   # wiki
            {"obj": "obj.mithril_arrow", "weight": 10, "count": 90},   # wiki
            {"obj": "obj.waterrune", "weight": 6, "count": 150},   # wiki
            {"obj": "obj.bloodrune", "weight": 3, "count": 17},   # wiki
            {"obj": "obj.deathrune", "weight": 5, "count": 23},   # wiki
            {"obj": "obj.mistrune", "weight": 2, "count": "25..75"},   # wiki
            {"obj": "obj.mudrune", "weight": 2, "count": "75..100"},   # wiki
            {"obj": "obj.steamrune", "weight": 2, "count": "40..60"},   # wiki
            {"obj": "obj.cert_mithril_ore", "weight": 4, "count": "10..20", "noted": True},   # wiki
            {"obj": "obj.cert_raw_lobster", "weight": 3, "count": 18, "noted": True},   # wiki
            {"obj": "obj.cert_raw_shark", "weight": 3, "count": 8, "noted": True},   # wiki
            {"obj": "obj.shark", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.cert_mithril_bar", "weight": 1, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_uncut_sapphire", "weight": 1, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_emerald", "weight": 1, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_ruby", "weight": 1, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 1, "count": 3, "noted": True},   # wiki
            {"obj": "obj.watermelon_seed", "weight": 3, "count": "5..15"},   # wiki
            {"obj": "obj.coins", "weight": 15, "count": "2000..3000"},   # wiki
            {"obj": "obj.cert_water_orb", "weight": 8, "count": "6..10", "noted": True},   # wiki
            {"obj": "obj.cert_vial_water", "weight": 4, "count": "40..50", "noted": True},   # wiki
            {"obj": "obj.water_talisman", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.oystershell", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.cert_seaweed", "weight": 2, "count": "20..30", "noted": True},   # wiki
            {"obj": "obj.cert_snape_grass", "weight": 2, "count": "20..30", "noted": True},   # wiki
            {"shared": "herb", "weight": 9},   # wiki
            {"shared": "rareSeed", "weight": 4},   # wiki
            {"shared": "gem", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.prif_crystal_shard", "num": 1, "den": 24, "count": "3..5"},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

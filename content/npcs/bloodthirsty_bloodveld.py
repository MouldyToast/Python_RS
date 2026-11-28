# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty Bloodveld."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [12568]
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 285, "strength": 217, "defence": 85, "hitpoints": 435, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 4350.0, "category": 'Bloodveld', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "I wouldn't want to get near that tongue."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1552    # bloodveld_attack
block_anim = 1550     # bloodveld_defend
death_anim = 1553     # bloodveld_death
death_anim_ticks = 1
extra_anims = {'bloodveld_attack_move': 8651}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (hard)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): main weights sum 138 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.vile_ashes"},   # cache param_46 (= wiki)
        {"obj": "obj.arceuus_corpse_bloodveld"},   # wiki  VERIFY: cache param_46=vile_ashes
    ],
    "main": {
        "total": 138,
        "entries": [
            {"obj": "obj.steel_axe", "weight": 4, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.steel_full_helm", "weight": 4, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.steel_scimitar", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.black_armoured_boots", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.mithril_sq_shield", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.mithril_chainbody", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.firerune", "weight": 8, "count": 60, "rolls": 9},   # wiki
            {"obj": "obj.bloodrune", "weight": 3, "count": 3, "rolls": 9},   # wiki
            {"obj": "obj.bloodrune", "weight": 5, "count": 10, "rolls": 9},   # wiki
            {"obj": "obj.bloodrune", "weight": 1, "count": 30, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 10, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 40, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 30, "count": 120, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 200, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 450, "rolls": 9},   # wiki
            {"obj": "obj.bones", "weight": 10, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.big_bones", "weight": 7, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.big_bones", "weight": 3, "count": 3, "rolls": 9},   # wiki
            {"obj": "obj.gold_ore", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.meat_pizza", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"shared": "herb", "weight": 1},   # wiki
            {"shared": "gem", "weight": 4},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.cert_raw_lobster", "num": 5, "den": 136, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_snape_grass", "num": 10, "den": 136, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.irit_seed", "num": 10, "den": 136, "count": "10..15"},   # wiki
            {"obj": "obj.cert_unicorn_horn", "num": 5, "den": 136, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_limpwurt_root", "num": 10, "den": 136, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_yew_logs", "num": 15, "den": 136, "count": "70..90", "noted": True},   # wiki
            {"obj": "obj.cert_raw_monkfish", "num": 15, "den": 136, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_white_berries", "num": 20, "den": 136, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.kwuarm_seed", "num": 30, "den": 136, "count": "8..15"},   # wiki
            {"obj": "obj.ranarr_seed", "num": 16, "den": 136, "count": "8..15"},   # wiki
        ],
    },
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

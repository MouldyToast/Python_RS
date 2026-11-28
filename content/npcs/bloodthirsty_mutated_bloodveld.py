# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty mutated Bloodveld."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [12569]
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 375, "strength": 285, "defence": 130, "hitpoints": 615, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 6150.0, "category": 'Bloodveld', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "I wouldn't want to get near that tongue."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1552    # bloodveld_attack
block_anim = 1550     # bloodveld_defend
death_anim = 1553     # bloodveld_death
death_anim_ticks = 1
extra_anims = {'bloodveld_attack_move': 8651}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (hard)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.vile_ashes"},   # cache param_46 (= wiki)
        {"obj": "obj.arceuus_corpse_bloodveld"},   # wiki  VERIFY: cache param_46=vile_ashes
        {"obj": "obj.prif_crystal_shard"},   # wiki  VERIFY: cache param_46=vile_ashes
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.black_med_helm", "weight": 5, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.mithril_axe", "weight": 5, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.mithril_battleaxe", "weight": 6, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.mithril_platebody", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_knife", "weight": 3, "count": 2, "rolls": 9},   # wiki
            {"obj": "obj.adamant_chainbody", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.mithril_full_helm", "weight": 8, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_longsword", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_scimitar", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.black_armoured_boots", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_dagger", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.airrune", "weight": 7, "count": 105, "rolls": 9},   # wiki
            {"obj": "obj.firerune", "weight": 9, "count": 75, "rolls": 9},   # wiki
            {"obj": "obj.bloodrune", "weight": 13, "count": 30, "rolls": 9},   # wiki
            {"obj": "obj.bloodrune", "weight": 10, "count": 7, "rolls": 9},   # wiki
            {"obj": "obj.soulrune", "weight": 7, "count": 4, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 350, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 11, "rolls": 9},   # wiki
            {"obj": "obj.bow_string", "weight": 4, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.gold_ore", "weight": 7, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.meat_pie", "weight": 5, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.mithril_bar", "weight": 5, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.strung_ruby_amulet", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"shared": "rareDrop", "weight": 3},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.cert_raw_lobster", "num": 5, "den": 166, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_snape_grass", "num": 10, "den": 166, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.irit_seed", "num": 10, "den": 166, "count": "10..15"},   # wiki
            {"obj": "obj.cert_unicorn_horn", "num": 5, "den": 166, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_limpwurt_root", "num": 10, "den": 166, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_yew_logs", "num": 15, "den": 166, "count": "70..90", "noted": True},   # wiki
            {"obj": "obj.cert_raw_monkfish", "num": 15, "den": 166, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_white_berries", "num": 20, "den": 166, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.kwuarm_seed", "num": 30, "den": 166, "count": "8..15"},   # wiki
            {"obj": "obj.ranarr_seed", "num": 30, "den": 166, "count": "8..15"},   # wiki
            {"obj": "obj.cert_blue_dragon_scale", "num": 16, "den": 166, "count": "20..40", "noted": True},   # wiki
        ],
    },
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

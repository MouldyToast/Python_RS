# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty Shadow Wyrm — spell caster."""
template = "spell_caster"
npc_ids = [12584, 12585]
spell = "fire_wave"          # inferred: wiki max_hit=41        VERIFY
max_hit = 41                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic, melee'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 450, "strength": 270, "defence": 125, "hitpoints": 480, "magic": 240, "ranged": 187}   # wiki
bonuses = {"attbns": 0, "strbns": 30, "amagic": 0, "mbns": 30, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 100, "dcrush": 100, "dmagic": 50, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 5520.0, "category": 'Wyrms', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Is it wyrm in here or is it just me?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8270    # wyrm_attack_melee
block_anim = 8266     # wyrm_walk (idle fallback)
death_anim = 8272     # wyrm_death
death_anim_ticks = 4
attack_sounds = ['synth_4085']
extra_anims = {'wyrm_attack_magic': 8271}   # db — review for spec use

# drops VERIFY (scraper): shared herb: unparseable access rate ''
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (hard)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.wyrm_bones"},   # cache param_46 (= wiki)
    ],
    "pre_roll": [
        {"obj": "obj.dragon_shortsword", "num": 1, "den": 2000},   # wiki
        {"obj": "obj.dragon_harpoon", "num": 1, "den": 2000},   # wiki
        {"obj": "obj.dragon_knife", "num": 1, "den": 2000, "count": "75..150"},   # wiki
        {"obj": "obj.dragon_thrownaxe", "num": 1, "den": 2000, "count": "75..150"},   # wiki
    ],
    "main": {
        "total": 76,
        "entries": [
            {"obj": "obj.adamant_axe", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.red_dragonhide_chaps", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_sq_shield", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_battleaxe", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_2h_sword", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.earth_battlestaff", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.dragon_dagger", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.firerune", "weight": 10, "count": 200, "rolls": 9},   # wiki
            {"obj": "obj.earthrune", "weight": 10, "count": "75..150", "rolls": 9},   # wiki
            {"obj": "obj.soulrune", "weight": 5, "count": "15..20", "rolls": 9},   # wiki
            {"obj": "obj.bloodrune", "weight": 5, "count": "25..30", "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": "950..1450", "rolls": 9},   # wiki
            {"obj": "obj.bass", "weight": 7, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 3, "count": "200..300", "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.rune_arrowheads", "weight": 2, "count": "8..12", "rolls": 9},   # wiki
            {"obj": "obj.adamant_arrowheads", "weight": 2, "count": "8..12", "rolls": 9},   # wiki
            {"shared": "herb", "weight": 4, "count": "1..2"},   # wiki
            {"shared": "rareSeed", "weight": 3},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.cert_raw_lobster", "num": 5, "den": 255, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_snape_grass", "num": 10, "den": 255, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.irit_seed", "num": 10, "den": 255, "count": "10..15"},   # wiki
            {"obj": "obj.cert_unicorn_horn", "num": 5, "den": 255, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_limpwurt_root", "num": 10, "den": 255, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_yew_logs", "num": 15, "den": 255, "count": "70..90", "noted": True},   # wiki
            {"obj": "obj.cert_raw_monkfish", "num": 15, "den": 255, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_white_berries", "num": 20, "den": 255, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.kwuarm_seed", "num": 30, "den": 255, "count": "8..15"},   # wiki
            {"obj": "obj.ranarr_seed", "num": 30, "den": 255, "count": "8..15"},   # wiki
            {"obj": "obj.cert_blue_dragon_scale", "num": 25, "den": 255, "count": "20..40", "noted": True},   # wiki
            {"obj": "obj.cert_raw_shark", "num": 20, "den": 255, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_red_spiders_eggs", "num": 25, "den": 255, "count": "40..60", "noted": True},   # wiki
            {"obj": "obj.cert_magic_logs", "num": 35, "den": 255, "count": "30..50", "noted": True},   # wiki
        ],
    },
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

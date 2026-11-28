# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty Basilisk Sentinel — spell caster."""
template = "spell_caster"
npc_ids = [12566]
spell = "fire_wave"          # inferred: wiki max_hit=42        VERIFY
max_hit = 42                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'magic, melee'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 411, "strength": 411, "defence": 274, "hitpoints": 780, "magic": 411, "ranged": 1}   # wiki
bonuses = {"attbns": 12, "strbns": 0, "amagic": 0, "mbns": 12, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 50, "dcrush": 10, "dmagic": 50, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 8580.0, "category": 'Basilisks', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 7.5   # wiki
examine = "Even phoenix tears won't help here."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1546    # basilisk_attack
block_anim = 1547     # basilisk_defend
death_anim = 8501     # basilisk_knight_death
death_anim_ticks = 6
extra_anims = {'basilisk_death': 1548, 'basilisk_knight_melee': 8499, 'basilisk_knight_magic': 8500}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (hard)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 52,
        "entries": [
            {"obj": "obj.adamant_platelegs", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_kiteshield", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_axe", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_dagger", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_scimitar", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_spear", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.astralrune", "weight": 6, "count": "15..35", "rolls": 9},   # wiki
            {"obj": "obj.naturerune", "weight": 6, "count": "15..30", "rolls": 9},   # wiki
            {"obj": "obj.lawrune", "weight": 6, "count": "20..30", "rolls": 9},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": "10..25", "rolls": 9},   # wiki
            {"obj": "obj.bloodrune", "weight": 3, "count": "8..20", "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": "500..2498", "rolls": 9},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 1, "count": "1..2", "noted": True, "rolls": 9},   # wiki
            {"shared": "usefulHerb", "weight": 3},   # wiki
            {"shared": "gem", "weight": 8},   # wiki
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
    "tertiary": [
        {"obj": "obj.rag_baby_basilisk_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.mystic_hat_light", "num": 1, "den": 256},   # wiki
        {"obj": "obj.poh_trophydrop_basilisk", "num": 1, "den": 1000},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.basilisk_jaw", "num": 1, "den": 1000},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

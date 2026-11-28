# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty basilisk."""
template = "melee"
npc_ids = [12565]
max_hit = 16                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 132, "strength": 147, "defence": 130, "hitpoints": 255, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 35, "dslash": 35, "dcrush": 0, "dmagic": 35, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 2550.0, "category": 'Basilisks', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "Let's hope I have some phoenix tears."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1546    # basilisk_attack
block_anim = 1547     # basilisk_defend
death_anim = 1548     # basilisk_death
death_anim_ticks = 2
extra_anims = {'basilisk_knight_melee': 8499, 'basilisk_knight_magic': 8500, 'basilisk_knight_death': 8501}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.mithril_axe", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.mithril_spear", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.steel_battleaxe", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_full_helm", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.mithril_kiteshield", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_dagger", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.waterrune", "weight": 8, "count": 75, "rolls": 9},   # wiki
            {"obj": "obj.naturerune", "weight": 5, "count": 15, "rolls": 9},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 3, "rolls": 9},   # wiki
            {"obj": "obj.naturerune", "weight": 1, "count": 37, "rolls": 9},   # wiki
            {"obj": "obj.adamantite_ore", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 44, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 17, "count": 200, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 132, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 11, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 440, "rolls": 9},   # wiki
            {"shared": "herb", "weight": 35},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.cert_raw_lobster", "num": 5, "den": 76, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_snape_grass", "num": 10, "den": 76, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.irit_seed", "num": 10, "den": 76, "count": "10..15"},   # wiki
            {"obj": "obj.cert_unicorn_horn", "num": 5, "den": 76, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_limpwurt_root", "num": 10, "den": 76, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_yew_logs", "num": 15, "den": 76, "count": "70..90", "noted": True},   # wiki
            {"obj": "obj.cert_raw_monkfish", "num": 15, "den": 76, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_white_berries", "num": 6, "den": 76, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.mystic_hat_light", "num": 1, "den": 512, "rolls": 9},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_baby_basilisk_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.poh_trophydrop_basilisk", "num": 1, "den": 2000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

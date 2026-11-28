# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty Turoth."""
template = "melee"
npc_ids = [12583]
max_hit = 43                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 306, "strength": 420, "defence": 154, "hitpoints": 292, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 40, "dcrush": 40, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 2993.0, "category": 'Turoth', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "He's one huge leg short!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1595    # turoth_attack
block_anim = 1596     # turoth_defend
death_anim = 1597     # turoth_death
death_anim_ticks = 1

# drops VERIFY (scraper): shared herb: unparseable access rate ''
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (hard)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_platelegs", "weight": 7, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.mithril_axe", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.mithril_kiteshield", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_full_helm", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_dagger", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.lawrune", "weight": 6, "count": 3, "rolls": 9},   # wiki
            {"obj": "obj.naturerune", "weight": 5, "count": 15, "rolls": 9},   # wiki
            {"obj": "obj.naturerune", "weight": 1, "count": 37, "rolls": 9},   # wiki
            {"obj": "obj.limpwurt_root", "weight": 7, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 44, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": 132, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 440, "rolls": 9},   # wiki
            {"shared": "herb", "weight": 31, "count": "1..3"},   # wiki
            {"shared": "rareSeed", "weight": 18},   # wiki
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
            {"obj": "obj.leafbladed_sword", "num": 1, "den": 500, "rolls": 9},   # wiki
            {"obj": "obj.mystic_robe_bottom_light", "num": 1, "den": 512, "rolls": 9},   # wiki
        ],
    },
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

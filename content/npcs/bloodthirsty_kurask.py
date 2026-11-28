# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty kurask."""
template = "melee"
npc_ids = [12576]
max_hit = 49                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 285, "strength": 480, "defence": 250, "hitpoints": 405, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 50, "dcrush": 5, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Kurask', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 2.5   # wiki
examine = 'Head honcho for the Kurask.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4234    # harmless_island_jungle_horror_attack
block_anim = 4232     # harmless_island_jungle_horror_block
death_anim = 4233     # harmless_island_jungle_horror_death
death_anim_ticks = 3
extra_anims = {'harmless_island_jungle_horror_attackb': 4235}   # db — review for spec use

# drops VERIFY (scraper): shared herb: unparseable access rate ''
# drops VERIFY (scraper): shared rareSeed: unparseable access rate ''
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (hard)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.prif_crystal_shard"},   # wiki
    ],
    "main": {
        "total": 124,
        "entries": [
            {"obj": "obj.mithril_kiteshield", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_longsword", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_axe", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.naturerune", "weight": 10, "count": 10, "rolls": 9},   # wiki
            {"obj": "obj.naturerune", "weight": 7, "count": 15, "rolls": 9},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": 30, "rolls": 9},   # wiki
            {"obj": "obj.limpwurt_seed", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 16, "count": "2000..3000", "rolls": 9},   # wiki
            {"obj": "obj.cert_flax", "weight": 6, "count": 100, "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.cert_white_berries", "weight": 6, "count": 12, "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.cert_big_bones", "weight": 5, "count": 20, "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 10000, "rolls": 9},   # wiki
            {"obj": "obj.cert_papaya", "weight": 4, "count": 10, "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.cert_coconut", "weight": 4, "count": 10, "noted": True, "rolls": 9},   # wiki
            {"shared": "herb", "weight": 18, "count": "1..3"},   # wiki
            {"shared": "rareSeed", "weight": 15},   # wiki
            {"shared": "gem", "weight": 6},   # wiki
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
            {"obj": "obj.leafbladed_sword", "num": 1, "den": 384, "rolls": 9},   # wiki
            {"obj": "obj.mystic_robe_top_light", "num": 1, "den": 512, "rolls": 9},   # wiki
            {"obj": "obj.leafbladed_battleaxe", "num": 1, "den": 1026, "rolls": 9},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.poh_trophydrop_kurask", "num": 1, "den": 3000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

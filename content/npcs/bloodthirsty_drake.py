# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty Drake."""
template = "ranged"
npc_ids = [12586]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 37                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'ranged melee, ranged'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 405, "strength": 420, "defence": 200, "hitpoints": 945, "magic": 450, "ranged": 360}   # wiki
bonuses = {"attbns": 0, "strbns": 12, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 40, "dstab": 60, "dslash": 100, "dcrush": 100, "dmagic": 20, "dlight": 150, "dstandard": 150, "dheavy": 150}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Drakes', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "It's really winging the whole dragon thing, isn't it?"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8275    # drake_melee
block_anim = 8274     # drake_ready (idle fallback)
death_anim = 8277     # drake_death_01
death_anim_ticks = 2
extra_anims = {'drake_ranged': 8276, 'drake_death_02': 8278}   # db — review for spec use

# drops VERIFY (scraper): shared herb: unparseable access rate ''
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy avantoe' rarity='1/{{#expr:1/(5*{{#var:herbbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy kwuarm' rarity='1/{{#expr:1/(5*{{#var:herbbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy ranarr weed' rarity='1/{{#expr:1/(4*{{#var:herbbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy snapdragon' rarity='1/{{#expr:1/(4*{{#var:herbbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy cadantine' rarity='1/{{#expr:1/(4*{{#var:herbbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy dwarf weed' rarity='1/{{#expr:1/(4*{{#var:herbbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy lantadyme' rarity='1/{{#expr:1/(3*{{#var:herbbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy torstol' rarity='1/{{#expr:1/(3*{{#var:herbbase}}) round 1}}'
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (hard)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): shared herb denominator 85 != main total 435
# drops VERIFY (scraper): shared rareSeed denominator 85 != main total 435
# drops VERIFY (scraper): shared gem denominator 85 != main total 435
# drops VERIFY (scraper): main weights sum 442 > modal denominator 435; total widened
drops = {
    "always": [
        {"obj": "obj.drake_bones"},   # cache param_46 (= wiki)
    ],
    "pre_roll": [
        {"obj": "obj.drake_tooth", "num": 1, "den": 512},   # wiki
        {"obj": "obj.drake_claw", "num": 1, "den": 512},   # wiki
        {"obj": "obj.dragon_thrownaxe", "num": 1, "den": 2000, "count": "100..200"},   # wiki
        {"obj": "obj.dragon_knife", "num": 1, "den": 2000, "count": "100..200"},   # wiki
    ],
    "main": {
        "total": 442,
        "entries": [
            {"obj": "obj.cert_raw_lobster", "weight": 5, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_snape_grass", "weight": 10, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.irit_seed", "weight": 10, "count": "10..15"},   # wiki
            {"obj": "obj.cert_unicorn_horn", "weight": 5, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_limpwurt_root", "weight": 10, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_yew_logs", "weight": 15, "count": "70..90", "noted": True},   # wiki
            {"obj": "obj.cert_raw_monkfish", "weight": 15, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_white_berries", "weight": 20, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.kwuarm_seed", "weight": 30, "count": "8..15"},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 30, "count": "8..15"},   # wiki
            {"obj": "obj.cert_blue_dragon_scale", "weight": 25, "count": "20..40", "noted": True},   # wiki
            {"obj": "obj.cert_raw_shark", "weight": 20, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_red_spiders_eggs", "weight": 25, "count": "40..60", "noted": True},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 35, "count": "30..50", "noted": True},   # wiki
            {"obj": "obj.cert_wine_of_zamorak", "weight": 30, "count": "30..50", "noted": True},   # wiki
            {"obj": "obj.dwarf_weed_seed", "weight": 40, "count": "5..8"},   # wiki
            {"obj": "obj.snapdragon_seed", "weight": 40, "count": "5..8"},   # wiki
            {"obj": "obj.cert_raw_mantaray", "weight": 30, "count": "40..60", "noted": True},   # wiki
            {"obj": "obj.toadflax_seed", "weight": 40, "count": "5..8"},   # wiki
            {"shared": "herb", "weight": 5, "count": "1..3"},   # wiki  VERIFY: access den 85 != total
            {"shared": "rareSeed", "weight": 1},   # wiki  VERIFY: access den 85 != total
            {"shared": "gem", "weight": 1},   # wiki  VERIFY: access den 85 != total
        ],
        "separate_rolls": [
            {"obj": "obj.rune_full_helm", "num": 3, "den": 85, "rolls": 9},   # wiki
            {"obj": "obj.red_dragonhide_body", "num": 2, "den": 85, "rolls": 9},   # wiki
            {"obj": "obj.black_dragon_vambraces", "num": 1, "den": 85, "rolls": 9},   # wiki
            {"obj": "obj.mystic_earth_staff", "num": 1, "den": 85, "rolls": 9},   # wiki
            {"obj": "obj.dragon_mace", "num": 1, "den": 85, "rolls": 9},   # wiki
            {"obj": "obj.firerune", "num": 10, "den": 85, "count": "100..200", "rolls": 9},   # wiki
            {"obj": "obj.naturerune", "num": 10, "den": 85, "count": "30..60", "rolls": 9},   # wiki
            {"obj": "obj.lawrune", "num": 10, "den": 85, "count": "25..50", "rolls": 9},   # wiki
            {"obj": "obj.deathrune", "num": 10, "den": 85, "count": "20..40", "rolls": 9},   # wiki
            {"obj": "obj.rune_arrow", "num": 10, "den": 85, "count": "35..65", "rolls": 9},   # wiki
            {"obj": "obj.coins", "num": 4, "den": 85, "count": "1000..2000", "rolls": 9},   # wiki
            {"obj": "obj.coins", "num": 1, "den": 85, "count": "5000..7000", "rolls": 9},   # wiki
            {"obj": "obj.cert_diamond", "num": 4, "den": 85, "count": "3..6", "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.swordfish", "num": 4, "den": 85, "count": "1..2", "rolls": 9},   # wiki
        ],
    },
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

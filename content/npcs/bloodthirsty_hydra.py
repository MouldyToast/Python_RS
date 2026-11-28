# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty Hydra."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [12588]
max_hit = 38                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'magic, ranged'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 100, "hitpoints": 1125, "magic": 375, "ranged": 375}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 100, "dslash": 200, "dcrush": 200, "dmagic": 200, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Hydras', "masters": ['konar']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "Don't forget to hydra-te."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7010    # superior_hydra_attack_magic
block_anim = 7002     # superior_hydra_idle (idle fallback)
death_anim = 8760     # superior_hydra_death
death_anim_ticks = 5
attack_sounds = ['synth_4103']
death_sounds = ['synth_4075', 'synth_4106']
extra_anims = {'superior_hydra_attack_ranged': 7008, 'superior_hydra_attack_special': 8759}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy avantoe' rarity='1/{{#expr:1/(5*{{#var:uht}}) round 2}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy ranarr weed' rarity='1/{{#expr:1/(4*{{#var:uht}}) round 2}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy snapdragon' rarity='1/{{#expr:1/(3*{{#var:uht}}) round 2}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy torstol' rarity='1/{{#expr:1/(3*{{#var:uht}}) round 2}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Diamond bolt tips' rarity='1/{{#expr:1/(10*{{#var:bolttipbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Ruby bolt tips' rarity='1/{{#expr:1/(9*{{#var:bolttipbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Emerald bolt tips' rarity='1/{{#expr:1/(9*{{#var:bolttipbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Dragonstone bolt tips' rarity='1/{{#expr:1/(7*{{#var:bolttipbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Onyx bolt tips' rarity='1/{{#expr:1/(3*{{#var:bolttipbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Sapphire bolt tips' rarity='1/{{#expr:1/(2*{{#var:bolttipbase}}) round 1}}'
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (hard)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (elite)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.hydra_bones"},   # cache param_46 (= wiki)
    ],
    "pre_roll": [
        {"obj": "obj.hydra_eye", "num": 100, "den": 36072},   # wiki
        {"obj": "obj.hydra_heart", "num": 100, "den": 36072},   # wiki
        {"obj": "obj.hydra_fang", "num": 100, "den": 36072},   # wiki
        {"obj": "obj.hydra_tail", "num": 1, "den": 1001},   # wiki
        {"obj": "obj.dragon_thrownaxe", "num": 1, "den": 2000, "count": "200..400"},   # wiki
        {"obj": "obj.dragon_knife", "num": 1, "den": 2001, "count": "200..400"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.black_dragonhide_chaps", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.cert_battlestaff", "weight": 2, "count": "2..3", "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.fire_battlestaff", "weight": 5, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.water_battlestaff", "weight": 5, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_platebody", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.mystic_robe_bottom", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.dragon_longsword", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.bloodrune", "weight": 9, "count": "15..45", "rolls": 9},   # wiki
            {"obj": "obj.chaosrune", "weight": 9, "count": "20..50", "rolls": 9},   # wiki
            {"obj": "obj.deathrune", "weight": 9, "count": "30..60", "rolls": 9},   # wiki
            {"obj": "obj.firerune", "weight": 9, "count": "70..90", "rolls": 9},   # wiki
            {"obj": "obj.lawrune", "weight": 9, "count": "30..60", "rolls": 9},   # wiki
            {"obj": "obj.waterrune", "weight": 9, "count": "70..90"},   # wiki
            {"obj": "obj.coins", "weight": 16, "count": "500..3500", "rolls": 9},   # wiki
            {"obj": "obj.monkfish", "weight": 11, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.1dose2combat", "weight": 4, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.cert_dragon_bones", "weight": 3, "count": "3..5", "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.1dose2restore", "weight": 6, "count": "1..2", "rolls": 9},   # wiki
            {"shared": "herb", "weight": 4, "count": "1..3"},   # wiki
            {"shared": "rareSeed", "weight": 4},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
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
        ],
    },
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

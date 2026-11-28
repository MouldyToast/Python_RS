# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Guardian Drake."""
template = "ranged"
npc_ids = [10400]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 4                # cache param_14
attack_style = 'ranged melee, ranged'        # wiki
# max_hit above is first of wiki "35 (melee), 39+ (spec)" (multi-style)   VERIFY
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 50)   # wiki
stats = {"attack": 270, "strength": 280, "defence": 200, "hitpoints": 590, "magic": 300, "ranged": 240}   # wiki
bonuses = {"attbns": 0, "strbns": 12, "amagic": 0, "mbns": 0, "arange": 40, "rngbns": 0, "dstab": 20, "dslash": 100, "dcrush": 100, "dmagic": 20, "dlight": 150, "dstandard": 150, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 7087.0, "category": 'Drakes', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 15.0   # wiki
examine = "It's really winging the whole dragon thing, isn't it?"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8275    # drake_melee
block_anim = 8274     # drake_ready (idle fallback)
death_anim = 8277     # drake_death_01
death_anim_ticks = 2
extra_anims = {'drake_ranged': 8276, 'drake_death_02': 8278}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy avantoe' rarity='1/{{#expr:1/(5*{{#var:herbbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy kwuarm' rarity='1/{{#expr:1/(5*{{#var:herbbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy ranarr weed' rarity='1/{{#expr:1/(4*{{#var:herbbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy snapdragon' rarity='1/{{#expr:1/(4*{{#var:herbbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy cadantine' rarity='1/{{#expr:1/(4*{{#var:herbbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy dwarf weed' rarity='1/{{#expr:1/(4*{{#var:herbbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy lantadyme' rarity='1/{{#expr:1/(3*{{#var:herbbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy torstol' rarity='1/{{#expr:1/(3*{{#var:herbbase}}) round 1}}'
# drops VERIFY (scraper): main weight rounded: 'Raw shark' 1.5/93 -> 2
# drops VERIFY (scraper): main weight rounded: 'Shark lure' 1.5/93 -> 2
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
        "total": 93,
        "entries": [
            {"obj": "obj.rune_full_helm", "weight": 3, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.red_dragonhide_body", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.black_dragon_vambraces", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.mystic_earth_staff", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.dragon_mace", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.firerune", "weight": 10, "count": "100..200", "rolls": 3},   # wiki
            {"obj": "obj.naturerune", "weight": 10, "count": "30..60", "rolls": 3},   # wiki
            {"obj": "obj.lawrune", "weight": 10, "count": "25..50", "rolls": 3},   # wiki
            {"obj": "obj.deathrune", "weight": 10, "count": "20..40", "rolls": 3},   # wiki
            {"obj": "obj.rune_arrow", "weight": 10, "count": "35..65", "rolls": 3},   # wiki
            {"obj": "obj.cert_raw_shark", "weight": 2, "count": "4..6", "noted": True},   # wiki
            {"obj": "obj.shark_lure", "weight": 2, "count": "8;10;12"},   # wiki
            {"obj": "obj.cert_raw_anglerfish", "weight": 1, "count": "4..6", "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": "1000..2000", "rolls": 3},   # wiki
            {"obj": "obj.cert_diamond", "weight": 4, "count": "3..6", "noted": True, "rolls": 3},   # wiki
            {"obj": "obj.swordfish", "weight": 4, "count": "1..2", "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": "5000..7000", "rolls": 3},   # wiki
            {"shared": "herb", "weight": 10, "count": 1},   # wiki
            {"shared": "rareSeed", "weight": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 10, "den": 128, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

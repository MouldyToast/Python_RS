# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Stingray."""
template = "melee"
npc_ids = [15218]
max_hit = 6                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'slash'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 130, "strength": 55, "defence": 25, "hitpoints": 106, "magic": 1, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 50, "dstandard": 50, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = "Has the potential to sting anyone, regardless of if they're called Ray."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13255   # npc_stingray01_attack01
block_anim = 13253    # npc_stingray01_idle01 (idle fallback)
death_anim = 13256    # npc_stingray01_death01
extra_anims = {'npc_stingray01_death_loop01': 13257}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Limpwurt seed' rarity='1/{{#expr:1/({{#var:uncseed}}*137) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Strawberry seed' rarity='1/{{#expr:1/({{#var:uncseed}}*131) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Marrentill seed' rarity='1/{{#expr:1/({{#var:uncseed}}*125) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Jangerberry seed' rarity='1/{{#expr:1/({{#var:uncseed}}*92) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarromin seed' rarity='1/{{#expr:1/({{#var:uncseed}}*85) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Wildblood seed' rarity='1/{{#expr:1/({{#var:uncseed}}*83) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Watermelon seed' rarity='1/{{#expr:1/({{#var:uncseed}}*63) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Toadflax seed' rarity='1/{{#expr:1/({{#var:rareseed}}*216 + {{#var:uncseed}}*27) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Harralander seed' rarity='1/{{#expr:1/({{#var:uncseed}}*56) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Snape grass seed' rarity='1/{{#expr:1/({{#var:uncseed}}*40) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Irit seed' rarity='1/{{#expr:1/({{#var:rareseed}}*148 + {{#var:uncseed}}*18) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Ranarr seed' rarity='1/{{#expr:1/({{#var:uncseed}}*39) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Belladonna seed' rarity='1/{{#expr:1/({{#var:rareseed}}*143 + {{#var:uncseed}}*18) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Whiteberry seed' rarity='1/{{#expr:1/({{#var:uncseed}}*34) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Mushroom spore' rarity='1/{{#expr:1/({{#var:uncseed}}*29) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Poison ivy seed' rarity='1/{{#expr:1/({{#var:rareseed}}*101 + {{#var:uncseed}}*13) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Avantoe seed' rarity='1/{{#expr:1/({{#var:rareseed}}*103 + {{#var:uncseed}}*12) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Cactus seed' rarity='1/{{#expr:1/({{#var:rareseed}}*96 + {{#var:uncseed}}*12) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Kwuarm seed' rarity='1/{{#expr:1/({{#var:rareseed}}*69 + {{#var:uncseed}}*9) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Potato cactus seed' rarity='1/{{#expr:1/({{#var:rareseed}}*70 + {{#var:uncseed}}*8) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Snapdragon seed' rarity='1/{{#expr:1/({{#var:rareseed}}*46 + {{#var:uncseed}}*5) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Cadantine seed' rarity='1/{{#expr:1/({{#var:rareseed}}*32 + {{#var:uncseed}}*4) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Lantadyme seed' rarity='1/{{#expr:1/({{#var:rareseed}}*23 + {{#var:uncseed}}*3) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Dwarf weed seed' rarity='1/{{#expr:1/({{#var:rareseed}}*14 + {{#var:uncseed}}*2) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Snape grass seed' rarity='1/{{#expr:1/({{#var:rareseed}}*20) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Torstol seed' rarity='1/{{#expr:1/({{#var:rareseed}}*9 + {{#var:uncseed}}*1) round 0'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy guam leaf' rarity='1/{{#expr:1/({{#var:hdt}}*32) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy marrentill' rarity='1/{{#expr:1/({{#var:hdt}}*24) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy tarromin' rarity='1/{{#expr:1/({{#var:hdt}}*18) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy harralander' rarity='1/{{#expr:1/({{#var:hdt}}*14) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy ranarr weed' rarity='1/{{#expr:1/({{#var:hdt}}*11 + {{#var:usefulHdt}}*4) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy irit leaf' rarity='1/{{#expr:1/({{#var:hdt}}*8) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy avantoe' rarity='1/{{#expr:1/({{#var:hdt}}*6 + {{#var:usefulHdt}}*5) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy kwuarm' rarity='1/{{#expr:1/({{#var:hdt}}*5) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy cadantine' rarity='1/{{#expr:1/({{#var:hdt}}*4) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy lantadyme' rarity='1/{{#expr:1/({{#var:hdt}}*3) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy dwarf weed' rarity='1/{{#expr:1/({{#var:hdt}}*3) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy snapdragon' rarity='1/{{#expr:1/({{#var:usefulHdt}}*4) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy torstol' rarity='1/{{#expr:1/({{#var:usefulHdt}}*3) round 1'
drops = {
    "pre_roll": [
        {"obj": "obj.ray_barbs", "num": 1, "den": 30},   # wiki
    ],
    "main": {
        "total": 100,
        "entries": [
            {"obj": "obj.cert_bucket_sand", "weight": 3, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_seaweed", "weight": 3, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.weapon_poison+", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.weapon_poison++", "weight": 2, "count": 1},   # wiki
            {"shared": "combatHerb", "weight": 4},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.coral_elkhorn_frag", "num": 18, "den": 500, "count": "1..2"},   # wiki
            {"obj": "obj.coral_pillar_frag", "num": 9, "den": 500, "count": "1..2"},   # wiki
            {"obj": "obj.coral_umbral_frag", "num": 3, "den": 500, "count": "1..2"},   # wiki
            {"obj": "obj.camphor_seed", "num": 15, "den": 400},   # wiki
            {"obj": "obj.ironwood_seed", "num": 4, "den": 400},   # wiki
            {"obj": "obj.rosewood_seed", "num": 1, "den": 400},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_stingray_skin", "num": 1, "den": 10},   # wiki
        {"obj": "obj.sailing_stingray_fin", "num": 1, "den": 2},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 185, "clue": "hard"},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Armoured kraken — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [15210]
spell = "wind_wave"          # inferred: wiki max_hit=18        VERIFY
max_hit = 18                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 150, "hitpoints": 231, "magic": 175, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": -63, "dlight": 175, "dstandard": 125, "dheavy": 125}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'Good luck finding a krack in this armour!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13217   # npc_kraken01_melee01
block_anim = 13214    # npc_kraken01_idle01 (idle fallback)
death_anim = 13218    # npc_kraken01_death01_loop
extra_anims = {'npc_kraken01_death01': 13219, 'npc_kraken01_magic01': 13225}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Toadflax seed' rarity='1/{{#expr:1/({{#var:rareseed}}*216 + {{#var:uncseed}}*27) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Irit seed' rarity='1/{{#expr:1/({{#var:rareseed}}*148 + {{#var:uncseed}}*18) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Belladonna seed' rarity='1/{{#expr:1/({{#var:rareseed}}*143 + {{#var:uncseed}}*18) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Avantoe seed' rarity='1/{{#expr:1/({{#var:rareseed}}*103 + {{#var:uncseed}}*12) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Poison ivy seed' rarity='1/{{#expr:1/({{#var:rareseed}}*101 + {{#var:uncseed}}*13) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Camphor seed' rarity='1/{{#expr:1/({{#var:sailseed}}*15) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Cactus seed' rarity='1/{{#expr:1/({{#var:rareseed}}*96 + {{#var:uncseed}}*12) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Potato cactus seed' rarity='1/{{#expr:1/({{#var:rareseed}}*70 + {{#var:uncseed}}*8) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Kwuarm seed' rarity='1/{{#expr:1/({{#var:rareseed}}*69 + {{#var:uncseed}}*9) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Snapdragon seed' rarity='1/{{#expr:1/({{#var:rareseed}}*46 + {{#var:uncseed}}*5) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Limpwurt seed' rarity='1/{{#expr:1/({{#var:uncseed}}*137) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Strawberry seed' rarity='1/{{#expr:1/({{#var:uncseed}}*131) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Cadantine seed' rarity='1/{{#expr:1/({{#var:rareseed}}*32 + {{#var:uncseed}}*4) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Marrentill seed' rarity='1/{{#expr:1/({{#var:uncseed}}*125) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Ironwood seed' rarity='1/{{#expr:1/({{#var:sailseed}}*4) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Jangerberry seed' rarity='1/{{#expr:1/({{#var:uncseed}}*92) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Lantadyme seed' rarity='1/{{#expr:1/({{#var:rareseed}}*23 + {{#var:uncseed}}*3) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarromin seed' rarity='1/{{#expr:1/({{#var:uncseed}}*85) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Wildblood seed' rarity='1/{{#expr:1/({{#var:uncseed}}*83) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Snape grass seed' rarity='1/{{#expr:1/({{#var:rareseed}}*20) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Watermelon seed' rarity='1/{{#expr:1/({{#var:uncseed}}*63) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Harralander seed' rarity='1/{{#expr:1/({{#var:uncseed}}*56) round 0'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Dwarf weed seed' rarity='1/{{#expr:1/({{#var:rareseed}}*14 + {{#var:uncseed}}*2) round 0'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Snape grass seed' rarity='1/{{#expr:1/({{#var:uncseed}}*40) round 0'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Ranarr seed' rarity='1/{{#expr:1/({{#var:uncseed}}*39) round 0'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Torstol seed' rarity='1/{{#expr:1/({{#var:rareseed}}*9 + {{#var:uncseed}}*1) round 0'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Whiteberry seed' rarity='1/{{#expr:1/({{#var:uncseed}}*34) round 0'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Mushroom spore' rarity='1/{{#expr:1/({{#var:uncseed}}*29) round 0'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Rosewood seed' rarity='1/{{#expr:1/({{#var:sailseed}}*1) round 0'
drops = {
    "pre_roll": [
        {"obj": "obj.dragon_sheet", "num": 1, "den": 140, "count": "1..2"},   # wiki
        {"obj": "obj.bottled_storm", "num": 1, "den": 500},   # wiki
        {"obj": "obj.sailing_boat_large_keel_part_dragon", "num": 1, "den": 600},   # wiki
        {"obj": "obj.sailing_boat_keel_part_dragon", "num": 1, "den": 800},   # wiki
        {"obj": "obj.sailing_paint_inky", "num": 1, "den": 2000},   # wiki
    ],
    "main": {
        "total": 119,
        "entries": [
            {"obj": "obj.deathrune", "weight": 10, "count": "40..65"},   # wiki
            {"obj": "obj.waterrune", "weight": 10, "count": "400..650"},   # wiki
            {"obj": "obj.bloodrune", "weight": 8, "count": "25..35"},   # wiki
            {"obj": "obj.rune_cannonball", "weight": 4, "count": "24..36"},   # wiki
            {"obj": "obj.battlestaff", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.water_battlestaff", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.earth_battlestaff", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.mystic_water_staff", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.mystic_earth_staff", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mystic_robe_bottom", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.raw_seaturtle", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "16000..18500"},   # wiki
            {"obj": "obj.plank_teak", "weight": 8, "count": "2..4"},   # wiki
            {"obj": "obj.boat_repair_kit_camphor", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.sailing_pirate_shipwreck_salvage", "weight": 2, "count": 1},   # wiki
            {"shared": "herb", "weight": 8},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_armoured_kraken_tentacle", "num": 1, "den": 2},   # wiki
        {"obj": "obj.sailing_armoured_kraken_ink_sac", "num": 1, "den": 10},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 160, "clue": "elite"},   # wiki
    ],
}

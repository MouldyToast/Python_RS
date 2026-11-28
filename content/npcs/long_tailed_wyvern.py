# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Long-tailed Wyvern."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7792]
attack_rate = 6                # cache param_14
attack_style = 'slash, typeless magic, icy breath'        # wiki
# max_hit above is first of wiki "13 (Melee), 10 (Magic), 10 (Icy breath with Elemental shield)" (multi-style)   VERIFY
respawn = 15                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 25)   # wiki
stats = {"attack": 125, "strength": 120, "defence": 90, "hitpoints": 200, "magic": 90, "ranged": 90}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 70, "dslash": 70, "dcrush": 70, "dmagic": 140, "dlight": 120, "dstandard": 120, "dheavy": 70}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 205.0, "category": 'Fossil Island Wyverns', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 2.5   # wiki
examine = 'Not a wyvern to get on the wrong end of.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7658    # fossil_npc_wyvern_flight_bite
block_anim = 7659     # fossil_npc_wyvern_flight_defend
death_anim = 7652     # fossil_npc_wyvern_flight_death
death_anim_ticks = 4
extra_anims = {'fossil_npc_wyvern_flight_claw': 7651, 'fossil_npc_wyvern_flight_breath': 7653, 'fossil_npc_wyvern_flight_fire': 7657}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy kwuarm' rarity='1/{{#expr:1/(40*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy cadantine' rarity='1/{{#expr:1/(32*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy dwarf weed' rarity='1/{{#expr:1/(32*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy lantadyme' rarity='1/{{#expr:1/(24*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Ranarr seed' rarity='1/{{#expr:1/(15*{{#var:seedbase}} + 2/123) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Snapdragon seed' rarity='1/{{#expr:1/(14*{{#var:seedbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Torstol seed' rarity='1/{{#expr:1/(11*{{#var:seedbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Watermelon seed' rarity='1/{{#expr:1/(10*{{#var:seedbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Willow seed' rarity='1/{{#expr:1/(10*{{#var:seedbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Mahogany seed' rarity='1/{{#expr:1/(9*{{#var:seedbase}} + (1/123 * 1/3)) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Maple seed' rarity='1/{{#expr:1/(9*{{#var:seedbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Teak seed' rarity='1/{{#expr:1/(9*{{#var:seedbase}} + (1/123 * 2/3)) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Yew seed' rarity='1/{{#expr:1/(9*{{#var:seedbase}} + 1/123) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Papaya tree seed' rarity='1/{{#expr:1/(7*{{#var:seedbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Magic seed' rarity='1/{{#expr:1/(6*{{#var:seedbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Palm tree seed' rarity='1/{{#expr:1/(5*{{#var:seedbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Spirit seed' rarity='1/{{#expr:1/(4*{{#var:seedbase}}) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Dragonfruit tree seed' rarity='1/{{#expr:1/(3*{{#var:seedbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Celastrus seed' rarity='1/{{#expr:1/(2*{{#var:seedbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Redwood tree seed' rarity='1/{{#expr:1/(2*{{#var:seedbase}}) round 1'
drops = {
    "always": [
        {"obj": "obj.wyvern_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 123,
        "entries": [
            {"obj": "obj.air_battlestaff", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.cert_battlestaff", "weight": 3, "count": "3..5", "noted": True},   # wiki
            {"obj": "obj.adamant_battleaxe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_full_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_pickaxe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_arrow", "weight": 6, "count": "38..42"},   # wiki
            {"obj": "obj.waterrune", "weight": 4, "count": 50},   # wiki
            {"obj": "obj.chaosrune", "weight": 4, "count": 15},   # wiki
            {"obj": "obj.lawrune", "weight": 4, "count": 15},   # wiki
            {"obj": "obj.deathrune", "weight": 4, "count": 15},   # wiki
            {"obj": "obj.bloodrune", "weight": 4, "count": 15},   # wiki
            {"obj": "obj.soulrune", "weight": 1, "count": 10},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite", "weight": 1, "count": "12..30"},   # wiki
            {"obj": "obj.unidentified_ranarr", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.unidentified_torstol", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.seaweed_seed", "weight": 2, "count": 12},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 8, "count": 150, "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 6, "count": "2..4", "noted": True},   # wiki
            {"obj": "obj.cert_teak_logs", "weight": 6, "count": 35, "noted": True},   # wiki
            {"obj": "obj.cert_snape_grass", "weight": 3, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 3, "count": "1..2", "noted": True},   # wiki
            {"obj": "obj.lobster", "weight": 8, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 11, "count": 3000},   # wiki
            {"obj": "obj.4doseprayerrestore", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.xbows_crossbow_unstrung_adamantite", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.fossil_calcite", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.fossil_pyrophosphite", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.fossil_volcanic_ash", "weight": 2, "count": "20..60"},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.granite_longsword", "num": 1, "den": 512},   # wiki
            {"obj": "obj.granite_boots", "num": 1, "den": 2560},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 118, "clue": "hard"},   # wiki
        {"obj": "obj.wyvern_visage", "num": 1, "den": 12000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

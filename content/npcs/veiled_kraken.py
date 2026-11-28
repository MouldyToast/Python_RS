# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Veiled kraken."""
template = "melee"
npc_ids = [15576]
max_hit = 19                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 200, "strength": 185, "defence": 115, "hitpoints": 225, "magic": 100, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 325, "dlight": 325, "dstandard": 325, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Wait, where is it?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13217   # npc_kraken01_melee01
block_anim = 13214    # npc_kraken01_idle01 (idle fallback)
death_anim = 13218    # npc_kraken01_death01_loop
extra_anims = {'npc_kraken01_death01': 13219, 'npc_kraken01_magic01': 13225}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Camphor seed' rarity='1/{{#expr:1/(15/20 * 2/272) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Ironwood seed' rarity='1/{{#expr:1/(4/20 * 2/272) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Rosewood seed' rarity='1/{{#expr:1/(1/20 * 2/272) round 1'
drops = {
    "pre_roll": [
        {"obj": "obj.dragon_cannon_barrel", "num": 1, "den": 500},   # wiki
        {"obj": "obj.dragon_sheet", "num": 4, "den": 500, "count": "1..2"},   # wiki
        {"obj": "obj.sailing_boat_keel_part_dragon", "num": 2, "den": 500},   # wiki
        {"obj": "obj.sailing_paint_inky", "num": 1, "den": 1900},   # wiki
        {"obj": "obj.sailing_boat_large_keel_part_dragon", "num": 2, "den": 500},   # wiki
    ],
    "main": {
        "total": 272,
        "entries": [
            {"obj": "obj.rune_cannonball", "weight": 10, "count": "80..100"},   # wiki
            {"obj": "obj.earthrune", "weight": 10, "count": "500..750"},   # wiki
            {"obj": "obj.waterrune", "weight": 10, "count": "500..750"},   # wiki
            {"obj": "obj.deathrune", "weight": 8, "count": "50..75"},   # wiki
            {"obj": "obj.bloodrune", "weight": 5, "count": "30..40"},   # wiki
            {"obj": "obj.dragon_cannonball", "weight": 3, "count": "25..35"},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite_tipped_onyx", "weight": 2, "count": "10..20"},   # wiki
            {"obj": "obj.earth_battlestaff", "weight": 30, "count": 1},   # wiki
            {"obj": "obj.mystic_earth_staff", "weight": 30, "count": 1},   # wiki
            {"obj": "obj.water_battlestaff", "weight": 30, "count": 1},   # wiki
            {"obj": "obj.mystic_water_staff", "weight": 30, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 20, "count": 1},   # wiki
            {"obj": "obj.rune_platelegs", "weight": 20, "count": 1},   # wiki
            {"obj": "obj.mystic_hat", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mystic_gloves", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mystic_boots", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.bigoysterpearls", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.boat_repair_kit_ironwood", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.sailing_merchant_shipwreck_salvage", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.giant_seaweed", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.village_snake_hide", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.raw_bluefin", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.raw_halibut", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.plank_camphor", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.boat_repair_kit_rosewood", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 9},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_veiled_kraken_ink_sac", "num": 1, "den": 10},   # wiki
        {"obj": "obj.sailing_veiled_kraken_tentacle", "num": 1, "den": 3},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 140, "clue": "elite"},   # wiki
    ],
}

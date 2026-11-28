# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vampyre kraken — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [15212]
spell = "fire_wave"          # inferred: wiki max_hit=22        VERIFY
max_hit = 22                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 115, "hitpoints": 311, "magic": 215, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": -63, "dlight": 120, "dstandard": 75, "dheavy": 60}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = "Well, that's just terrifying."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13217   # npc_kraken01_melee01
block_anim = 13214    # npc_kraken01_idle01 (idle fallback)
death_anim = 13218    # npc_kraken01_death01_loop
extra_anims = {'npc_kraken01_death01': 13219, 'npc_kraken01_magic01': 13225}   # db — review for spec use

drops = {
    "pre_roll": [
        {"obj": "obj.bottled_storm", "num": 1, "den": 300},   # wiki
        {"obj": "obj.dragon_sheet", "num": 1, "den": 150, "count": "1..2"},   # wiki
        {"obj": "obj.sailing_boat_keel_part_dragon", "num": 1, "den": 300},   # wiki
        {"obj": "obj.sailing_boat_large_keel_part_dragon", "num": 1, "den": 300},   # wiki
        {"obj": "obj.sailing_paint_inky", "num": 1, "den": 1500},   # wiki
    ],
    "main": {
        "total": 120,
        "entries": [
            {"obj": "obj.deathrune", "weight": 10, "count": "50..75"},   # wiki
            {"obj": "obj.waterrune", "weight": 10, "count": "500..750"},   # wiki
            {"obj": "obj.bloodrune", "weight": 8, "count": "30..40"},   # wiki
            {"obj": "obj.rune_cannonball", "weight": 4, "count": "48..60"},   # wiki
            {"obj": "obj.dragon_cannonball", "weight": 2, "count": "30..42"},   # wiki
            {"obj": "obj.battlestaff", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.water_battlestaff", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.fire_battlestaff", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.mystic_water_staff", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.mystic_fire_staff", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mystic_robe_top", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.raw_seaturtle", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "17500..20000"},   # wiki
            {"obj": "obj.plank_mahogany", "weight": 8, "count": "3..5"},   # wiki
            {"obj": "obj.boat_repair_kit_ironwood", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.sailing_fremennik_shipwreck_salvage", "weight": 2, "count": 1},   # wiki
            {"shared": "herb", "weight": 8},   # wiki
            {"shared": "rareSeed", "weight": 8},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.camphor_seed", "num": 15, "den": 2400},   # wiki
            {"obj": "obj.ironwood_seed", "num": 4, "den": 2400},   # wiki
            {"obj": "obj.rosewood_seed", "num": 1, "den": 2400},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_vampyre_kraken_ink_sac", "num": 1, "den": 10},   # wiki
        {"obj": "obj.sailing_vampyre_kraken_tentacle", "num": 1, "den": 2},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 150, "clue": "elite"},   # wiki
    ],
}

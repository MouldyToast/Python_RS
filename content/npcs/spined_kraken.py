# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spined kraken — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [15208]
spell = "water_blast"          # inferred: wiki max_hit=14        VERIFY
max_hit = 14                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 75, "hitpoints": 177, "magic": 135, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": -63, "dlight": 120, "dstandard": 75, "dheavy": 60}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'An invertebrate with a bit of backbone.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13217   # npc_kraken01_melee01
block_anim = 13214    # npc_kraken01_idle01 (idle fallback)
death_anim = 13218    # npc_kraken01_death01_loop
extra_anims = {'npc_kraken01_death01': 13219, 'npc_kraken01_magic01': 13225}   # db — review for spec use

# drops VERIFY (scraper): clue (hard): unparseable rarity 'Rare'
drops = {
    "pre_roll": [
        {"obj": "obj.sailing_paint_inky", "num": 1, "den": 2500},   # wiki
    ],
    "main": {
        "total": 109,
        "entries": [
            {"obj": "obj.waterrune", "weight": 10, "count": "250..400"},   # wiki
            {"obj": "obj.deathrune", "weight": 10, "count": "35..50"},   # wiki
            {"obj": "obj.bloodrune", "weight": 8, "count": "20..30"},   # wiki
            {"obj": "obj.adamant_cannonball", "weight": 4, "count": "24..36"},   # wiki
            {"obj": "obj.rune_cannonball", "weight": 2, "count": "18..24"},   # wiki
            {"obj": "obj.water_battlestaff", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.mystic_water_staff", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.air_battlestaff", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.battlestaff", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_chainbody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.raw_shark", "weight": 14, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": "8000..12000"},   # wiki
            {"obj": "obj.plank_teak", "weight": 8, "count": "2..4"},   # wiki
            {"obj": "obj.sailing_pirate_shipwreck_salvage", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.boat_repair_kit_mahogany", "weight": 1, "count": 1},   # wiki
            {"shared": "rareSeed", "weight": 8},   # wiki
            {"shared": "herb", "weight": 8},   # wiki
            {"shared": "gem", "weight": 7},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.camphor_seed", "num": 15, "den": 2180},   # wiki
            {"obj": "obj.ironwood_seed", "num": 4, "den": 2180},   # wiki
            {"obj": "obj.rosewood_seed", "num": 1, "den": 2180},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_spined_kraken_ink_sac", "num": 1, "den": 10},   # wiki
        {"obj": "obj.sailing_spined_kraken_tentacle", "num": 1, "den": 2},   # wiki
    ],
}

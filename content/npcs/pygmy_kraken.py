# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Pygmy kraken — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [15206]
spell = "water_bolt"          # inferred: wiki max_hit=10        VERIFY
max_hit = 10                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 50, "hitpoints": 150, "magic": 90, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": -63, "dlight": 120, "dstandard": 75, "dheavy": 60}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'With a small size comes a greater amount, so watch out.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13217   # npc_kraken01_melee01
block_anim = 13214    # npc_kraken01_idle01 (idle fallback)
death_anim = 13218    # npc_kraken01_death01_loop
extra_anims = {'npc_kraken01_death01': 13219, 'npc_kraken01_magic01': 13225}   # db — review for spec use

# drops VERIFY (scraper): clue (medium): unparseable rarity 'Rare'
drops = {
    "pre_roll": [
        {"obj": "obj.sailing_paint_inky", "num": 1, "den": 3000},   # wiki
    ],
    "main": {
        "total": 108,
        "entries": [
            {"obj": "obj.waterrune", "weight": 10, "count": "100..150"},   # wiki
            {"obj": "obj.deathrune", "weight": 10, "count": "20..25"},   # wiki
            {"obj": "obj.bloodrune", "weight": 6, "count": "10..15"},   # wiki
            {"obj": "obj.adamant_cannonball", "weight": 2, "count": "18..24"},   # wiki
            {"obj": "obj.water_battlestaff", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.battlestaff", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mithril_chainbody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.raw_swordfish", "weight": 14, "count": 1},   # wiki
            {"obj": "obj.raw_bass", "weight": 14, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": "3000..5000"},   # wiki
            {"obj": "obj.plank_teak", "weight": 8, "count": "2..4"},   # wiki
            {"obj": "obj.swamp_tar", "weight": 6, "count": "10..25"},   # wiki
            {"obj": "obj.boat_repair_kit_teak", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.sailing_large_shipwreck_salvage", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 8},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.coral_elkhorn_frag", "num": 6, "den": 540},   # wiki
            {"obj": "obj.coral_pillar_frag", "num": 3, "den": 540},   # wiki
            {"obj": "obj.coral_umbral_frag", "num": 1, "den": 540},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_pygmy_kraken_tentacle", "num": 1, "den": 2},   # wiki
        {"obj": "obj.sailing_pygmy_kraken_ink_sac", "num": 1, "den": 10},   # wiki
    ],
}

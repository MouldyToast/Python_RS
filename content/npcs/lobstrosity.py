# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Lobstrosity."""
template = "melee"
npc_ids = [7796]
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 25                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 25)   # wiki
stats = {"attack": 60, "strength": 80, "defence": 40, "hitpoints": 50, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 50, "dcrush": 15, "dmagic": 99, "dlight": 70, "dstandard": 70, "dheavy": 70}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 50.0, "category": 'Scorpions', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'An extremely vicious lobster type thing.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6265    # lobster_update_attack
block_anim = 6266     # lobster_update_defend
death_anim = 6267     # lobster_update_death
death_anim_ticks = 5

drops = {
    "always": [
        {"obj": "obj.raw_lobster"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 118,
        "entries": [
            {"obj": "obj.waterrune", "weight": 8, "count": 100},   # wiki
            {"obj": "obj.chaosrune", "weight": 8, "count": 20},   # wiki
            {"obj": "obj.deathrune", "weight": 5, "count": 10},   # wiki
            {"obj": "obj.naturerune", "weight": 6, "count": 10},   # wiki
            {"obj": "obj.seaweed_seed", "weight": 6, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 9, "count": 1000},   # wiki
            {"obj": "obj.fossil_puffer_fish", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.cert_giant_seaweed", "weight": 8, "count": 6, "noted": True},   # wiki
            {"obj": "obj.cert_seaweed", "weight": 8, "count": 6, "noted": True},   # wiki
            {"obj": "obj.cert_toads_legs", "weight": 6, "count": 2, "noted": True},   # wiki
            {"obj": "obj.cert_brut_caviar", "weight": 5, "count": 2, "noted": True},   # wiki
            {"obj": "obj.bigoysterpearls", "weight": 4, "count": 1},   # wiki
            {"shared": "herb", "weight": 14},   # wiki
            {"shared": "rareSeed", "weight": 5},   # wiki
            {"shared": "gem", "weight": 3},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.unidentified_kwuarm", "num": 15, "den": 944, "rolls": 2},   # wiki
            {"obj": "obj.unidentified_cadantine", "num": 3, "den": 236, "rolls": 2},   # wiki
            {"obj": "obj.unidentified_lantadyme", "num": 9, "den": 944, "rolls": 2},   # wiki
            {"obj": "obj.unidentified_dwarf_weed", "num": 3, "den": 326, "rolls": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Rock lobster."""
template = "melee"
npc_ids = [5944]
max_hit = 11                    # wiki
attack_rate = 2                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 25)   # wiki
stats = {"attack": 100, "strength": 100, "defence": 100, "hitpoints": 150, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 100, "dslash": 100, "dcrush": 50, "dmagic": 50, "dlight": 150, "dstandard": 150, "dheavy": 90}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 2.5   # wiki
examine = "It wasn't a rock... it was a rock lobster!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2859    # dagannoth_rock_lobster_attack
block_anim = 2860     # dagannoth_rock_lobster_defend
death_anim = 2862     # dagannoth_rock_lobster_death
death_anim_ticks = 2

drops = {
    "always": [
        {"obj": "obj.raw_lobster"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.earthrune", "weight": 10, "count": "1..20"},   # wiki
            {"obj": "obj.waterrune", "weight": 10, "count": "1..20"},   # wiki
            {"obj": "obj.steel_arrow", "weight": 10, "count": "1..10"},   # wiki
            {"obj": "obj.iron_arrow", "weight": 10, "count": "1..20"},   # wiki
            {"obj": "obj.blankrune_high", "weight": 10, "count": 4},   # wiki
            {"obj": "obj.seaweed", "weight": 10, "count": "1..3"},   # wiki
            {"obj": "obj.soda_ash", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.snape_grass", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.edible_seaweed", "weight": 10, "count": "1..3"},   # wiki
            {"obj": "obj.lobster_pot", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.tinderbox", "weight": 10, "count": 1},   # wiki
            {"shared": "herb", "weight": 3},   # wiki
            {"shared": "seed", "weight": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 128, "clue": "medium"},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dagannoth."""
template = "melee"
npc_ids = [3185, 5943]
max_hit = 15                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 76, "strength": 78, "defence": 65, "hitpoints": 95, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 50, "strbns": 50, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 50, "dcrush": 50, "dmagic": 50, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 99.6, "category": 'Dagannoth', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 5.0   # wiki
examine = 'A darkened horror from the ocean depths...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1341    # horror_dagannoth_attack
block_anim = 1340     # horror_dagannoth_defend
death_anim = 1342     # horror_dagannoth_death
death_anim_ticks = 3
extra_anims = {'horror_dagannoth_rangeattack': 1343}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.vikinggloves", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.viking_top_darkbrown", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.viking_cloak_darkbrown", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.steel_axe", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.mithril_javelin", "weight": 10, "count": 3},   # wiki
            {"obj": "obj.steel_arrow", "weight": 5, "count": 15},   # wiki
            {"obj": "obj.viking_shield", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.viking_helmet", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.viking_sword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.waterrune", "weight": 10, "count": 10},   # wiki
            {"obj": "obj.naturerune", "weight": 10, "count": "1..10"},   # wiki
            {"obj": "obj.bloodrune", "weight": 2, "count": "1..10"},   # wiki
            {"obj": "obj.lawrune", "weight": 10, "count": "1..10"},   # wiki
            {"obj": "obj.dagganoth_hide", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.tinderbox", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.raw_lobster", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.smalloysterpearls", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 26},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 38},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 47},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 81},   # wiki
            {"obj": "obj.keg_of_beer", "weight": 2, "count": 1},   # wiki
            {"shared": "herb", "weight": 4},   # wiki
            {"shared": "rareSeed", "weight": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.viking_helmet_crush", "num": 1, "den": 2048},   # wiki
            {"obj": "obj.viking_helmet_range", "num": 1, "den": 2048},   # wiki
            {"obj": "obj.viking_helmet_magic", "num": 1, "den": 2048},   # wiki
            {"obj": "obj.viking_helmet_slash", "num": 1, "den": 2048},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_dagganoth_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.arceuus_corpse_dagannoth", "num": 1, "den": 40},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 128, "clue": "medium"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

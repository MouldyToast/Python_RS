# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dagannoth."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [2259, 5942]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 20                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'ranged'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 10, "strength": 10, "defence": 75, "hitpoints": 85, "magic": 1, "ranged": 100}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 10, "dcrush": 90, "dmagic": 200, "dlight": 150, "dstandard": 150, "dheavy": 150}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 85.0, "category": 'Dagannoth', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'A spiney horror from the ocean depths...'   # wiki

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
            {"obj": "obj.viking_cloak_darkbrown", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mithril_javelin", "weight": 2, "count": "1..3"},   # wiki
            {"obj": "obj.steel_arrow", "weight": 10, "count": "1..30"},   # wiki
            {"obj": "obj.dagganoth_range_feet", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.dagganoth_range_gloves", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.viking_shield", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.viking_helmet", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.viking_sword", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.casket", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.bigoysterpearls", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.opal_bolttips", "weight": 10, "count": "1..20"},   # wiki
            {"obj": "obj.seaweed", "weight": 30, "count": "1..10"},   # wiki
            {"obj": "obj.edible_seaweed", "weight": 8, "count": "1..5"},   # wiki
            {"obj": "obj.raw_bass", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "1..140"},   # wiki
            {"obj": "obj.dagganoth_range_body_part", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.dagganoth_range_leg_part", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.dagganoth_range_head_part", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.keg_of_beer", "weight": 2, "count": 1},   # wiki
            {"shared": "herb", "weight": 8},   # wiki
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
        {"obj": "obj.arceuus_corpse_dagannoth", "num": 1, "den": 35},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 128, "clue": "medium"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

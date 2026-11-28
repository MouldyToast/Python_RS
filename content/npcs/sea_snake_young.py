# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Sea Snake Young."""
template = "melee"
npc_ids = [1097]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 20)   # wiki
stats = {"attack": 90, "strength": 70, "defence": 70, "hitpoints": 85, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 85.0, "category": 'Sea Snakes', "masters": ['vannaka']}   # wiki
poisonous = {"damage": 7}   # wiki — poisons the player on hit
examine = "Snake, snake, oh, it's a young snake..."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3538    # royal_sea_snake_attack
block_anim = 3539     # royal_sea_snake_defend
death_anim = 3540     # royal_sea_snake_death
death_anim_ticks = 4
extra_anims = {'royal_sea_snake_mother_defend': 4038, 'royal_sea_snake_mother_death': 4039, 'royal_sea_snake_mother_attack': 4040, 'royal_sea_snake_mother_ranged_attack': 4041}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 133 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 133,
        "entries": [
            {"obj": "obj.waterrune", "weight": 2, "count": 15},   # wiki
            {"obj": "obj.mistrune", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.slayerguide_broad_arrows", "weight": 2, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 60, "count": 44},   # wiki
            {"obj": "obj.coins", "weight": 11, "count": 32},   # wiki
            {"obj": "obj.coins", "weight": 9, "count": 24},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 23},   # wiki
            {"obj": "obj.adamant_dart_tip", "weight": 10, "count": 2},   # wiki
            {"obj": "obj.fishing_bait", "weight": 4, "count": 50},   # wiki
            {"obj": "obj.pearl_bolttips", "weight": 4, "count": 3},   # wiki
            {"obj": "obj.water_orb", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.raw_bass", "weight": 4, "count": 2},   # wiki
            {"obj": "obj.raw_lobster", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.seaweed", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.edible_seaweed", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.smalloysterpearls", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.bigoysterpearls", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.casket", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 5},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 128, "clue": "medium"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}

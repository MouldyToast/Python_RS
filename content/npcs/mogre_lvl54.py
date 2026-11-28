# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Mogre."""
template = "melee"
npc_ids = [15230, 15232]
max_hit = 6                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 40, "strength": 50, "defence": 40, "hitpoints": 59, "magic": 1, "ranged": 60}   # wiki
bonuses = {"attbns": 22, "strbns": 20, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 43.5, "category": 'Mogres, Ogres', "masters": ['mazchna', 'vannaka']}   # wiki
examine = 'It thinks it can take down an entire boat. Maybe it can?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13248   # npc_sea_mogre_attack_melee01
block_anim = 13246    # npc_sea_mogre_idle01 (idle fallback)
death_anim = 13249    # npc_sea_mogre_death_float
death_anim_ticks = 2
extra_anims = {'npc_sea_mogre_death_loop': 13250, 'npc_sea_mogre_death_sink': 13251}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # wiki
    ],
    "pre_roll": [
        {"obj": "obj.mudskipper_hat", "num": 2, "den": 60},   # wiki
        {"obj": "obj.mudskipper_flippers", "num": 1, "den": 60},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.raw_swordfish", "weight": 20, "count": 1},   # wiki
            {"obj": "obj.raw_tuna", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.raw_pike", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.raw_shark", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.raw_salmon", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.raw_herring", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.raw_sardine", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.fishing_bait", "weight": 23, "count": "10..40"},   # wiki
            {"obj": "obj.seaweed", "weight": 16, "count": 1},   # wiki
            {"obj": "obj.oystershell", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.waterrune", "weight": 6, "count": "20..40"},   # wiki
            {"obj": "obj.giant_seaweed", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.staff_of_water", "weight": 1, "count": 1},   # wiki
            # {"weight": 1, "count": 1},  # VERIFY unresolved: wiki name 'Fishbowl#Water'
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_sea_mogre_mace", "num": 1, "den": 3},   # wiki
        {"obj": "obj.sailing_sea_mogre_head", "num": 1, "den": 10},   # wiki
    ],
}

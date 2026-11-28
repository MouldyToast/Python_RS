# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Sourhog."""
template = "ranged"
npc_ids = [10435, 10436]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 6                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush, ranged'        # wiki
# max_hit above is first of wiki "6, 20-30 (without Reinforced goggles)" (multi-style)   VERIFY
respawn = 15                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 35, "strength": 30, "defence": 25, "hitpoints": 40, "magic": 25, "ranged": 35}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 20, "dstab": 0, "dslash": 30, "dcrush": 10, "dmagic": 30, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 40.0, "category": 'Sourhogs', "masters": ['spria']}   # wiki
examine = 'This piggy really did go to market.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8769    # sourhog_attack_melee
block_anim = 8767     # sourhog_idle (idle fallback)
death_anim = 8771     # sourhog_death
death_anim_ticks = 4
death_sounds = ['synth_2317']
extra_anims = {'sourhog_attack_ranged': 8770, 'sourhog_death_slayer_npc': 8772}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 110,
        "entries": [
            {"obj": "obj.adamant_scimitar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mindrune", "weight": 6, "count": "3..10"},   # wiki
            {"obj": "obj.airrune", "weight": 6, "count": "5..15"},   # wiki
            {"obj": "obj.earthrune", "weight": 6, "count": "5..15"},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": "1..5"},   # wiki
            {"obj": "obj.chaosrune", "weight": 5, "count": "1..5"},   # wiki
            {"obj": "obj.steel_arrow", "weight": 5, "count": "3..7"},   # wiki
            {"obj": "obj.coins", "weight": 15, "count": "5..30"},   # wiki
            {"obj": "obj.limpwurt_root", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.cabbage", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.potato", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.cooking_apple", "weight": 5, "count": 1},   # wiki
            {"shared": "herb", "weight": 10},   # wiki
            {"shared": "seed", "weight": 15},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}

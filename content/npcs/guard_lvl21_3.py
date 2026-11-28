# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Guard."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [3010, 3011]
max_hit = 3                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6489    # fai_varrock_guard_attack
block_anim = 6488     # fai_varrock_guard_defend
death_anim = 6490     # fai_varrock_guard_death
death_anim_ticks = 2

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Key (medium)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.xbows_crossbow_bolts_iron", "weight": 10, "count": "2..12"},   # wiki
            {"obj": "obj.steel_arrow", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.bronze_arrow", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 2, "count": 6},   # wiki
            {"obj": "obj.earthrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.firerune", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.bloodrune", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.naturerune", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.steel_arrow", "weight": 1, "count": 5},   # wiki
            {"obj": "obj.bronze_arrow", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 19, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 16, "count": 7},   # wiki
            {"obj": "obj.coins", "weight": 9, "count": 12},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 25},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 17},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 30},   # wiki
            {"nothing": True, "weight": 8},   # wiki
            {"obj": "obj.iron_dagger", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.body_talisman", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.grain", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.iron_ore", "weight": 1, "count": 1},   # wiki
            {"shared": "seed", "weight": 18},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 128, "clue": "medium"},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jogre."""
template = "melee"
npc_ids = [2234]
max_hit = 8                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 25)   # wiki
stats = {"attack": 46, "strength": 48, "defence": 43, "hitpoints": 70, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 22, "strbns": 21, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Green and aggressive.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2930    # champions_jogre_attack
block_anim = 2931     # champions_jogre_ready (idle fallback)

# drops VERIFY (scraper): shared herb: unparseable access rate ''
drops = {
    "always": [
        {"obj": "obj.tbwt_jogre_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 129,
        "entries": [
            {"obj": "obj.bronze_spear", "weight": 30, "count": 1},   # wiki
            {"obj": "obj.iron_spear", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.naturerune", "weight": 10, "count": 2},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": 10},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.steel_javelin", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.unidentified_rogues_purse", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.unidentified_snake_weed", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.village_trade_sticks", "weight": 27, "count": 22},   # wiki
            {"obj": "obj.pineapple", "weight": 8, "count": 2},   # wiki
            {"obj": "obj.knife", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.bones", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.big_bones", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.big_bones", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.bones", "weight": 2, "count": 1},   # wiki
            {"nothing": True, "weight": 2},   # wiki
            {"shared": "herb", "weight": 6},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_jogre_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 129, "clue": "medium"},   # wiki
        {"obj": "obj.champions_challenge_jogre", "num": 1, "den": 5000},   # wiki
    ],
}

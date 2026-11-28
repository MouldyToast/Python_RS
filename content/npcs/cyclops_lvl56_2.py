# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Cyclops."""
template = "melee"
npc_ids = [2097]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 47, "strength": 50, "defence": 46, "hitpoints": 55, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 55.0, "category": 'Hill Giants', "masters": ['mazchna', 'vannaka']}   # wiki
examine = 'A one-eyed man eater.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4652    # giant_update_basic_attack
block_anim = 4651     # giant_update_basic_defend
death_anim = 4653     # giant_update_basic_death
death_anim_ticks = 5

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Key (medium)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.iron_dagger", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.iron_full_helm", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.iron_kiteshield", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.steel_longsword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_arrow", "weight": 6, "count": 3},   # wiki
            {"obj": "obj.firerune", "weight": 3, "count": 15},   # wiki
            {"obj": "obj.waterrune", "weight": 3, "count": 7},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.steel_arrow", "weight": 2, "count": 10},   # wiki
            {"obj": "obj.mindrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.cosmicrune", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": 6},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.deathrune", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 14, "count": 38},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 52},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 15},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 8},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 88},   # wiki
            {"obj": "obj.limpwurt_root", "weight": 11, "count": 1},   # wiki
            {"obj": "obj.beer", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.body_talisman", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.hillgiant_boss_key", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 7},   # wiki
            {"shared": "seed", "weight": 18},   # wiki
            {"shared": "gem", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_giant", "num": 1, "den": 25},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 50, "clue": "beginner"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.champions_challenge_giant", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}

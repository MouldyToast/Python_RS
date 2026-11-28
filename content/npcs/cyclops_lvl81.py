# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Cyclops."""
template = "melee"
npc_ids = [2235, 2236]
max_hit = 12                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 60, "strength": 70, "defence": 48, "hitpoints": 110, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 22, "strbns": 30, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 110.0, "category": 'Hill Giants', "masters": ['mazchna', 'vannaka']}   # wiki
examine = 'A one-eyed man-eater.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4652    # giant_update_basic_attack
block_anim = 4651     # giant_update_basic_defend
death_anim = 4653     # giant_update_basic_death
death_anim_ticks = 5

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 100,
        "entries": [
            {"obj": "obj.black_knife", "weight": 16, "count": "4..13"},   # wiki
            {"obj": "obj.steel_chainbody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_2h_sword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_chainbody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_dagger", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_mace", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_sword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_battleaxe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_2h_sword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_longsword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_med_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.black_2h_sword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_dagger", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_longsword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_mace", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.black_sword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.black_longsword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.black_dagger", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_2h_sword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 40, "count": "3..102"},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "5..204"},   # wiki
            {"shared": "herb", "weight": 3},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 512, "clue": "hard"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}

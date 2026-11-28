# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Cyclops."""
template = "melee"
npc_ids = [2137, 2138, 2139, 2140, 2141, 2142]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 15                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 95, "strength": 75, "defence": 55, "hitpoints": 150, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 150.0, "category": 'Hill Giants', "masters": ['mazchna', 'vannaka']}   # wiki
examine = '{{*}} A one-eyed man eater.<br/>{{*}} A one-eyed woman eater.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4652    # giant_update_basic_attack
block_anim = 4651     # giant_update_basic_defend
death_anim = 4653     # giant_update_basic_death
death_anim_ticks = 5

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "pre_roll": [
        {"obj": "obj.dragon_parryingdagger", "num": 1, "den": 100},   # wiki
    ],
    "main": {
        "total": 100,
        "entries": [
            {"obj": "obj.adamant_2h_sword", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.mithril_dart", "weight": 6, "count": 12},   # wiki
            {"obj": "obj.adamant_dagger", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.black_full_helm", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.black_mace", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.mithril_scimitar", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.mithril_kiteshield", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.steel_platebody", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.steel_chainbody", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.black_knife", "weight": 4, "count": 22},   # wiki
            {"obj": "obj.mithril_platelegs", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.black_dagger", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamant_sq_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 11, "count": 96},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": "350..449"},   # wiki
            {"obj": "obj.lobster", "weight": 7, "count": 1},   # wiki
            {"shared": "herb", "weight": 4},   # wiki
            {"shared": "rareDrop", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 256, "clue": "hard"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}

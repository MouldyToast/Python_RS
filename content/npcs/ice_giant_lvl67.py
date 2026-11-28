# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ice giant."""
template = "melee"
npc_ids = [7878, 7879, 7880]
max_hit = 10                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'slash'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 100)   # wiki
stats = {"attack": 40, "strength": 60, "defence": 40, "hitpoints": 100, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 29, "strbns": 31, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 3, "dcrush": 2, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 100.0, "category": 'Ice Giants', "masters": ['krystilia', 'vannaka']}   # wiki
examine = "He's got icicles in his beard."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4672    # giant_update_ice_attack
block_anim = 4671     # giant_update_ice_defend
death_anim = 4673     # giant_update_ice_death
death_anim_ticks = 8

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 62,
        "entries": [
            {"obj": "obj.mithril_axe", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.adamant_sword", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.mithril_platelegs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_dagger", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_mace", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_sq_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_dagger", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_arrow", "weight": 6, "count": "5..14"},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": 6},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": 5},   # wiki
            {"obj": "obj.lawrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.bloodrune", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.cosmicrune", "weight": 1, "count": 4},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 15},   # wiki
            {"obj": "obj.deathrune", "weight": 1, "count": 3},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 100},   # wiki
            {"obj": "obj.jug_wine", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.cert_mithril_ore", "weight": 1, "count": 3, "noted": True},   # wiki
            {"shared": "gem", "weight": 4},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.arceuus_corpse_giant", "num": 1, "den": 21},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.champions_challenge_giant", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}

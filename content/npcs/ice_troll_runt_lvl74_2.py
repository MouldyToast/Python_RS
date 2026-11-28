# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ice troll runt."""
template = "melee"
npc_ids = [1874]
max_hit = 17                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 60, "strength": 70, "defence": 70, "hitpoints": 60, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 60, "strbns": 60, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 60, "dcrush": 30, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 63.0, "category": 'Trolls', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 5.0   # wiki
examine = 'An ice troll youngling.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 284     # troll_attack
block_anim = 285      # troll_block
death_anim = 287      # troll_death
death_anim_ticks = 1
extra_anims = {'troll_ready_sword': 925, 'troll_walk_sword': 1140, 'troll_rock_throw': 1142, 'troll_treetrunk_attack': 1158, 'troll_rock_throw_lefthand': 1488}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_med_helm", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.black_warhammer", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.steel_warhammer", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamant_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamnt_warhammer", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_sq_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.earthrune", "weight": 8, "count": 60},   # wiki
            {"obj": "obj.naturerune", "weight": 5, "count": 7},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.earthrune", "weight": 1, "count": 45},   # wiki
            {"obj": "obj.earthrune", "weight": 1, "count": 25},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 35},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 100},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 8},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 50},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 250},   # wiki
            {"obj": "obj.cert_coal", "weight": 3, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_raw_mackerel", "weight": 2, "count": 3, "noted": True},   # wiki
            {"shared": "herb", "weight": 15},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_troll", "num": 1, "den": 45},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}

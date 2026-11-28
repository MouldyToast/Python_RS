# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Pee Hat."""
template = "melee"
npc_ids = [927]
max_hit = 23                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 20)   # wiki
stats = {"attack": 50, "strength": 100, "defence": 50, "hitpoints": 120, "magic": 0, "ranged": 0}   # wiki
bonuses = {"attbns": 40, "strbns": 70, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 25, "dslash": 25, "dcrush": 40, "dmagic": 200, "dlight": 200, "dstandard": 200, "dheavy": 200}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 126.0, "category": 'Trolls', "masters": ['vannaka', 'chaeldar', 'nieve', 'duradel']}   # wiki
xp_bonus = 5.0   # wiki
examine = 'A nasty looking troll.'   # wiki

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
            {"obj": "obj.steel_platebody", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.black_warhammer", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.steel_warhammer", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamant_axe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_sq_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.granite_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_platebody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_warhammer", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.earthrune", "weight": 8, "count": 80},   # wiki
            {"obj": "obj.naturerune", "weight": 5, "count": 16},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 4},   # wiki
            {"obj": "obj.earthrune", "weight": 1, "count": 65},   # wiki
            {"obj": "obj.earthrune", "weight": 1, "count": 25},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 40},   # wiki
            {"obj": "obj.coins", "weight": 25, "count": 135},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 190},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 20},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 420},   # wiki
            {"obj": "obj.cert_coal", "weight": 3, "count": 6, "noted": True},   # wiki
            {"obj": "obj.cert_raw_tuna", "weight": 2, "count": 4, "noted": True},   # wiki
            {"shared": "herb", "weight": 15},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_troll_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.arceuus_corpse_troll", "num": 1, "den": 28},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

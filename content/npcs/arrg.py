# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Arrg."""
template = "melee"
npc_ids = [643]
attack_rate = 4                # cache param_14
attack_style = 'slash, ranged'        # wiki
# max_hit above is first of wiki "38 (melee), 30 (ranged)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 70, "strength": 140, "defence": 40, "hitpoints": 140, "magic": 0, "ranged": 70}   # wiki
bonuses = {"attbns": 60, "strbns": 100, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 35, "dslash": 60, "dcrush": 35, "dmagic": 200, "dlight": 200, "dstandard": 200, "dheavy": 200}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 150.5, "category": 'Trolls', "masters": ['vannaka', 'chaeldar', 'nieve', 'duradel']}   # wiki
xp_bonus = 7.5   # wiki
examine = 'A massive, scary-looking troll.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 284     # troll_attack
block_anim = 285      # troll_block
death_anim = 287      # troll_death
death_anim_ticks = 1
extra_anims = {'troll_ready_sword': 925, 'troll_walk_sword': 1140, 'troll_rock_throw': 1142, 'troll_treetrunk_attack': 1158, 'troll_rock_throw_lefthand': 1488}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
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
            {"obj": "obj.cert_coal", "weight": 3, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_raw_mackerel", "weight": 2, "count": 3, "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 35},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 100},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 8},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 50},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 250},   # wiki
            {"shared": "herb", "weight": 15},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_troll_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.arceuus_corpse_troll", "num": 1, "den": 45},   # wiki
    ],
}

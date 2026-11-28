# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dinky the drink troll."""
template = "melee"
npc_ids = [15171]
attack_rate = 4                # cache param_14
attack_style = 'melee'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 70, "strength": 140, "defence": 40, "hitpoints": 140, "magic": 0, "ranged": 0}   # wiki
slayer = {"xp": 4.0, "category": 'Trolls', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = -97.5   # wiki
examine = 'Likes drink... hates people stepping on him.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 284     # troll_attack
block_anim = 285      # troll_block
death_anim = 287      # troll_death
death_anim_ticks = 1
extra_anims = {'troll_ready_sword': 925, 'troll_walk_sword': 1140, 'troll_rock_throw': 1142, 'troll_treetrunk_attack': 1158, 'troll_rock_throw_lefthand': 1488}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (no wiki 100% section)
    ],
    "main": {
        "total": 10,
        "entries": [
            {"obj": "obj.kebab", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.beer", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.asgarnian_ale", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dwarven_stout", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.wizards_mind_bomb", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.brandy", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.whisky", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rum", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.vodka", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.gin", "weight": 1, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_troll_bone", "num": 1, "den": 4},   # wiki
    ],
}

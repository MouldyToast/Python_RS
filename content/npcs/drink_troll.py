# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Drink troll."""
template = "melee"
npc_ids = [15164]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 9, "strength": 9, "defence": 9, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 1.0, "category": 'Trolls', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = -97.5   # wiki
examine = 'Likes drink... hates people.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 284     # troll_attack
block_anim = 285      # troll_block
death_anim = 287      # troll_death
death_anim_ticks = 1
extra_anims = {'troll_ready_sword': 925, 'troll_walk_sword': 1140, 'troll_rock_throw': 1142, 'troll_treetrunk_attack': 1158, 'troll_rock_throw_lefthand': 1488}   # db — review for spec use

drops = {
    "main": {
        "total": 10,
        "entries": [
            {"obj": "obj.asgarnian_ale", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.beer", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.brandy", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dwarven_stout", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.gin", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.kebab", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rum", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.vodka", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.whisky", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.wizards_mind_bomb", "weight": 1, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_troll_bone", "num": 1, "den": 4},   # wiki
    ],
}

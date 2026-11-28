# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""River troll."""
template = "melee"
npc_ids = [6737]
max_hit = 14                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 20)   # wiki
stats = {"attack": 130, "strength": 130, "defence": 130, "hitpoints": 170, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 4.0, "category": 'Trolls', "masters": ['vannaka', 'chaeldar', 'nieve', 'duradel']}   # wiki
xp_bonus = -97.5   # wiki
examine = 'Likes fish... hates people.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 284     # troll_attack
block_anim = 285      # troll_block
death_anim = 287      # troll_death
death_anim_ticks = 1
extra_anims = {'troll_ready_sword': 925, 'troll_walk_sword': 1140, 'troll_rock_throw': 1142, 'troll_treetrunk_attack': 1158, 'troll_rock_throw_lefthand': 1488}   # db — review for spec use

drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.raw_tuna", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.raw_salmon", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.raw_herring", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.raw_pike", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.raw_sardine", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.raw_swordfish", "weight": 19, "count": 1},   # wiki
            {"obj": "obj.raw_shark", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.fishing_bait", "weight": 27, "count": 5},   # wiki
            {"obj": "obj.fishing_bait", "weight": 9, "count": 15},   # wiki
            {"obj": "obj.fishing_bait", "weight": 13, "count": 30},   # wiki
            {"obj": "obj.fishing_bait", "weight": 2, "count": 50},   # wiki
            {"obj": "obj.feather", "weight": 4, "count": 20},   # wiki
            {"obj": "obj.feather", "weight": 4, "count": 40},   # wiki
            {"obj": "obj.oystershell", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.3dosefisherspotion", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.casket", "weight": 5, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_troll_bone", "num": 1, "den": 4},   # wiki
    ],
}

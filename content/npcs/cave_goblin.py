# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Cave goblin."""
template = "melee"
npc_ids = [6434, 6435, 6436, 6437]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 10, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 10.0, "category": 'Goblins', "masters": ['turael', 'spria']}   # wiki
examine = 'A goblin with big bulging eyes.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6001    # dorgesh_goblin_unarmed_attack
block_anim = 6002     # dorgesh_goblin_unarmed_defend
death_anim = 6003     # dorgesh_goblin_death
death_anim_ticks = 4
extra_anims = {'dorgesh_goblin_walk_spear': 6005, 'dorgesh_goblin_ready_spear': 6006, 'dorgesh_goblin_club_attack': 6007, 'dorgesh_goblin_spear_block': 6008}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 50,
        "entries": [
            {"obj": "obj.bodyrune", "weight": 5, "count": 7},   # wiki
            {"obj": "obj.waterrune", "weight": 5, "count": 6},   # wiki
            {"obj": "obj.earthrune", "weight": 5, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 9},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 15},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 20},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 1},   # wiki
            {"nothing": True, "weight": 6},   # wiki
            {"obj": "obj.hammer", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.brass_necklace", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.tinderbox", "weight": 4, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_cave_goblin_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 64, "clue": "beginner"},   # wiki
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
        {"obj": "obj.champions_challenge_goblin", "num": 1, "den": 5000},   # wiki
    ],
}

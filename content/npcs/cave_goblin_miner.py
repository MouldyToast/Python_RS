# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Cave goblin miner."""
template = "melee"
npc_ids = [5330, 5331, 5332, 5333, 5336, 5337, 5338, 5339]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 10, "strength": 12, "defence": 7, "hitpoints": 10, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 10.0, "category": 'Goblins', "masters": ['turael', 'spria']}   # wiki
examine = 'This one is slacking off.'   # wiki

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
        "total": 128,
        "entries": [
            {"nothing": True, "weight": 28},   # wiki
            {"obj": "obj.cave_goblin_mining_helmet_unlit", "weight": 20, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 6},   # wiki
            {"obj": "obj.iron_ore", "weight": 20, "count": 7},   # wiki
            {"obj": "obj.tinderbox", "weight": 20, "count": 1},   # wiki
            {"obj": "obj.iron_ore", "weight": 15, "count": 2},   # wiki
            {"obj": "obj.silver_ore", "weight": 5, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_cave_goblin_bone", "num": 1, "den": 4},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Undead Lumberjack."""
template = "melee"
npc_ids = [5681, 5682, 5683, 5684, 5685, 5686, 5687, 5688]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 117, "strength": 16, "defence": 14, "hitpoints": 14, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 0.0, "category": 'Zombies', "masters": ['turael', 'spria', 'mazchna']}   # wiki
xp_bonus = -100.0   # wiki
examine = "He is one, but he's not alright."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5970    # ramble_zombie_attack
block_anim = 5971     # ramble_zombie_defend
death_anim = 5972     # ramble_zombie_death
death_anim_ticks = 6

drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
        {"obj": "obj.woodplank"},   # wiki  VERIFY: cache param_46=bones
    ],
    "main": {
        "total": 4,
        "entries": [
            {"obj": "obj.ramble_lumberjack_top", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.ramble_lumberjack_legs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.ramble_lumberjack_hat", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.ramble_lumberjack_boots", "weight": 1, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
    ],
}

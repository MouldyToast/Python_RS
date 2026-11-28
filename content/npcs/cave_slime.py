# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Cave slime."""
template = "melee"
npc_ids = [480]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 15                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 13, "strength": 13, "defence": 35, "hitpoints": 25, "magic": 13, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 25.0, "category": 'Cave Slimes', "masters": ['turael', 'spria', 'mazchna']}   # wiki
poisonous = {"damage": 3}   # wiki — poisons the player on hit
examine = 'A foul-smelling blob of protoplasm.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1789    # cave_slime_attack
block_anim = 1791     # cave_slime_defend
death_anim = 1792     # cave_slime_death
death_anim_ticks = 2

drops = {
    "always": [
        {"obj": "obj.swamp_tar", "count": "1..6"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.bronze_axe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.iron_sword", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.bronze_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.iron_kiteshield", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_armoured_boots", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.waterrune", "weight": 5, "count": 15},   # wiki
            {"obj": "obj.earthrune", "weight": 3, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 30, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 39, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 22},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 46},   # wiki
            {"obj": "obj.torch_unlit", "weight": 11, "count": 1},   # wiki
            {"obj": "obj.oil_lantern_frame", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.gold_bar", "weight": 2, "count": 1},   # wiki
            {"shared": "gem", "weight": 4},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
    ],
}

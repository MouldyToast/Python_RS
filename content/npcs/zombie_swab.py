# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zombie swab."""
template = "melee"
npc_ids = [619, 620, 621, 622, 623, 624]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 37                   # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 45, "strength": 50, "defence": 50, "hitpoints": 50, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 50.0, "category": 'Zombies', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'He talks a good fight.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5647    # brain_zombie_pirate_wanderers_attack
block_anim = 5648     # brain_zombie_pirate_wanderers_defend
death_anim = 5649     # brain_zombie_pirate_wanderers_death
death_anim_ticks = 4

drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_scimitar", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.iron_dagger", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.bolt", "weight": 3, "count": "2..12"},   # wiki
            {"obj": "obj.airrune", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.cosmicrune", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.bodyrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.waterrune", "weight": 1, "count": 17},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 21, "count": 18},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 26},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 35},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 40},   # wiki
            {"obj": "obj.fishing_bait", "weight": 21, "count": 7},   # wiki
            {"obj": "obj.fishing_bait", "weight": 5, "count": 10},   # wiki
            {"obj": "obj.deal_karamthulhu", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.iron_ore", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.eye_patch", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.deal_rusty_scimitar", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 30},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_zombie_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
    ],
}

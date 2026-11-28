# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Undead chicken."""
template = "melee"
npc_ids = [2993]
max_hit = 0                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 3, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": -47, "strbns": -42, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -42, "dslash": -42, "dcrush": -42, "dmagic": -42, "dlight": -42, "dstandard": -42, "dheavy": -42}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 3.0, "category": 'Birds, Zombies', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'Yep, definitely a chicken... an undead chicken.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5387    # lore_chicken_attack
block_anim = 5388     # lore_chicken_defend
death_anim = 5389     # lore_chicken_death
death_anim_ticks = 6

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        # {"obj": None},  # VERIFY unresolved: wiki name 'Raw chicken (undead)'
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.feather", "weight": 64, "count": 5},   # wiki
            {"obj": "obj.feather", "weight": 32, "count": 15},   # wiki
            {"nothing": True, "weight": 32},   # wiki
        ],
    },
}

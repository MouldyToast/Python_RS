# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Scorpia's offspring."""
template = "ranged"
npc_ids = [6616]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 2                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'ranged'        # wiki
respawn = 5                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 2, "magic": 1, "ranged": 30}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 900, "rngbns": -30, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": -40, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 2.0, "category": 'Scorpions', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
poisonous = {"damage": 6}   # wiki — poisons the player on hit
examine = 'A scuttling little scorpion with an incredibly vicious tail.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6261    # small_scorpion_update_attack
block_anim = 6259     # small_scorpion_update_defend
death_anim = 6260     # small_scorpion_update_death
death_anim_ticks = 5

drops = {
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 10, "condition": "wilderness"},   # wiki
        {"obj": "obj.arceuus_corpse_scorpion", "num": 1, "den": 25},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 100, "clue": "beginner"},   # wiki
    ],
}

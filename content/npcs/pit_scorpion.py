# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Pit Scorpion."""
template = "melee"
npc_ids = [3026]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 25)   # wiki
stats = {"attack": 23, "strength": 23, "defence": 23, "hitpoints": 32, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 5, "dcrush": 5, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 32.0, "category": 'Scorpions', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'Tiny, annoying, stinging thing.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6261    # small_scorpion_update_attack
block_anim = 6259     # small_scorpion_update_defend
death_anim = 6260     # small_scorpion_update_death
death_anim_ticks = 5

drops = {
    "tertiary": [
        {"obj": "obj.arceuus_corpse_scorpion", "num": 1, "den": 25},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 100, "clue": "beginner"},   # wiki
    ],
}

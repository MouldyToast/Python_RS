# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""King Scorpion."""
template = "melee"
npc_ids = [3027]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 25                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 20)   # wiki
stats = {"attack": 30, "strength": 29, "defence": 23, "hitpoints": 30, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 5, "dslash": 15, "dcrush": 15, "dmagic": 0, "dlight": 5, "dstandard": 5, "dheavy": 5}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 30.0, "category": 'Scorpions', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
examine = "Wow! Scorpions shouldn't grow that big."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6254    # scorpion_update_attack_tail
block_anim = 6255     # scorpion_update_defend
death_anim = 6256     # scorpion_update_death
death_anim_ticks = 5

drops = {
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 4, "condition": "wilderness"},   # wiki
        {"obj": "obj.arceuus_corpse_scorpion", "num": 1, "den": 25},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 100, "clue": "beginner"},   # wiki
    ],
}

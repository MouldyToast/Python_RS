# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Scorpion."""
template = "melee"
npc_ids = [5242]
max_hit = 15                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 25)   # wiki
stats = {"attack": 50, "strength": 50, "defence": 10, "hitpoints": 15, "magic": 10, "ranged": 1}   # wiki
bonuses = {"attbns": 100, "strbns": 100, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 15.0, "category": 'Scorpions', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
poisonous = {"damage": 1}   # wiki — poisons the player on hit
examine = "It's an extremely dangerous looking scorpion."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6254    # scorpion_update_attack_tail
block_anim = 6255     # scorpion_update_defend
death_anim = 6256     # scorpion_update_death
death_anim_ticks = 5

drops = {
    "always": [
        {"obj": "obj.dwarf_rock_page1"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 10, "condition": "wilderness"},   # wiki
        {"obj": "obj.arceuus_corpse_scorpion", "num": 1, "den": 25},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 100, "clue": "beginner"},   # wiki
    ],
}

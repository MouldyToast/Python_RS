# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Scorpion."""
template = "melee"
npc_ids = [14940]
max_hit = 0                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 35                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 25)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 2, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": -35, "strbns": -58, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -53, "dslash": -53, "dcrush": -53, "dmagic": -53, "dlight": -53, "dstandard": -53, "dheavy": -53}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 2.0, "category": 'Scorpions', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
examine = 'Tiny, annoying, stinging thing.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6261    # small_scorpion_update_attack
block_anim = 6259     # small_scorpion_update_defend
death_anim = 6260     # small_scorpion_update_death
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

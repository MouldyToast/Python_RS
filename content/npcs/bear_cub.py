# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bear Cub."""
template = "melee"
npc_ids = [3908, 3909]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 25)   # wiki
stats = {"attack": 10, "strength": 15, "defence": 10, "hitpoints": 20, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 20.0, "category": 'Bears', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'Cute. But deadly.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4926    # bear_rework_cub_attack
block_anim = 4928     # bear_rework_cub_defend
death_anim = 4930     # bear_rework_cub_death
death_anim_ticks = 3

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Bear ribs' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.fur"},   # wiki
        {"obj": "obj.raw_bear_meat"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.arceuus_corpse_bear", "num": 1, "den": 25},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 90, "clue": "beginner"},   # wiki
    ],
}

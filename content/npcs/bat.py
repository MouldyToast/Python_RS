# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bat."""
template = "melee"
npc_ids = [2827, 10888, 14042]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 35                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 35)   # wiki
stats = {"attack": 5, "strength": 5, "defence": 5, "hitpoints": 8, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 2, "dslash": 2, "dcrush": 5, "dmagic": 2, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 8.0, "category": 'Bats', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'An annoying flappy thing.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4915    # bat_rework_attack
block_anim = 4916     # bat_rework_defend
death_anim = 4917     # bat_rework_death
death_anim_ticks = 4
extra_anims = {'bat_rework_death_small': 4918}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bat_bones"},   # cache param_46 (= wiki)
    ],
    "tertiary": [
        {"obj": "obj.rag_bat_bone", "num": 1, "den": 4},   # wiki
    ],
}

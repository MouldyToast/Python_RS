# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Giant bat."""
template = "melee"
npc_ids = [2834, 4504, 6824]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 35                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 10)   # wiki
stats = {"attack": 22, "strength": 22, "defence": 22, "hitpoints": 32, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 10, "dcrush": 12, "dmagic": 10, "dlight": 8, "dstandard": 8, "dheavy": 8}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 32.0, "category": 'Bats', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'An annoying flappy thing.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4915    # bat_rework_attack
block_anim = 4916     # bat_rework_defend
death_anim = 4917     # bat_rework_death
death_anim_ticks = 4
extra_anims = {'bat_rework_death_small': 4918}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Giant bat wing' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.bat_bones"},   # cache param_46 (= wiki)
    ],
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 5, "condition": "wilderness"},   # wiki
    ],
}

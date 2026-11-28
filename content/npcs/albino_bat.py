# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Albino bat."""
template = "melee"
npc_ids = [1039]
max_hit = 7                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 35                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 40)   # wiki
stats = {"attack": 57, "strength": 57, "defence": 30, "hitpoints": 33, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 33.0, "category": 'Bats', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = "It's all white by me."   # wiki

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
}

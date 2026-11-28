# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Revenant cyclops."""
template = "melee"
npc_ids = [7934]
max_hit = 16                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush, ranged, magic'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = ['undead', 'revenant']                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 60, "strength": 73, "defence": 49, "hitpoints": 110, "magic": 65, "ranged": 70}   # wiki
bonuses = {"attbns": 53, "strbns": 64, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 110, "dslash": 130, "dcrush": 135, "dmagic": 10, "dlight": 135, "dstandard": 135, "dheavy": 95}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 119.0, "category": 'Revenants, Ghosts', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
xp_bonus = 7.5   # wiki
examine = 'The ghost of a cyclops slain long ago.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4652    # giant_update_basic_attack
block_anim = 4651     # giant_update_basic_defend
death_anim = 4653     # giant_update_basic_death
death_anim_ticks = 5

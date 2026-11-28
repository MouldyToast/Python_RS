# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ghost."""
template = "melee"
npc_ids = [2531, 2532, 2533, 2534]
max_hit = 7                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 40                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 50)   # wiki
stats = {"attack": 63, "strength": 63, "defence": 68, "hitpoints": 75, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 45, "dslash": 45, "dcrush": 5, "dmagic": -5, "dlight": 45, "dstandard": 45, "dheavy": 45}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 75.0, "category": 'Ghosts', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'Eeek! A ghost!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5532    # ghost_update_normal_attack
block_anim = 5533     # ghost_update_normal_defend
death_anim = 5534     # ghost_update_normal_death
death_anim_ticks = 6

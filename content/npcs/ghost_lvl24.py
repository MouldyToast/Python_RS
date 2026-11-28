# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ghost."""
template = "melee"
npc_ids = [5370]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 50)   # wiki
stats = {"attack": 23, "strength": 20, "defence": 23, "hitpoints": 20, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 20.0, "category": 'Ghosts', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'Spooky.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5540    # ghost_update_tendrill_attack
block_anim = 5541     # ghost_update_tendrill_defend
death_anim = 5542     # ghost_update_tendrill_death
death_anim_ticks = 6
extra_anims = {'ghost_update_tendrill_attack_merge': 10119, 'ghost_update_tendrill_attack_thrall': 11101, 'ghost_update_tendrill_death_thrall': 11595, 'ghost_update_tendrill_defend_thrall': 11744}   # db — review for spec use

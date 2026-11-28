# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ghost."""
template = "melee"
npc_ids = [94, 96, 98]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 40                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 50)   # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 5, "dstandard": 5, "dheavy": 5}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 25.0, "category": 'Ghosts'}   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5532    # ghost_update_normal_attack
block_anim = 5533     # ghost_update_normal_defend
death_anim = 5534     # ghost_update_normal_death
death_anim_ticks = 6

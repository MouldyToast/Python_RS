# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ghost."""
template = "melee"
npc_ids = [85, 86, 87, 88, 89, 90, 91, 92, 93, 95, 97, 99, 472, 473, 474, 505, 506, 507, 3975, 3976, 3977, 3978, 3979, 7263, 7264]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 40                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 50)   # wiki
stats = {"attack": 13, "strength": 13, "defence": 18, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 5, "dslash": 5, "dcrush": 5, "dmagic": -5, "dlight": 5, "dstandard": 5, "dheavy": 5}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 25.0, "category": 'Ghosts', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'Eeek! A ghost!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5540    # ghost_update_tendrill_attack
block_anim = 5541     # ghost_update_tendrill_defend
death_anim = 5542     # ghost_update_tendrill_death
death_anim_ticks = 6
extra_anims = {'ghost_update_tendrill_attack_merge': 10119, 'ghost_update_tendrill_attack_thrall': 11101, 'ghost_update_tendrill_death_thrall': 11595, 'ghost_update_tendrill_defend_thrall': 11744}   # db — review for spec use

drops = {
    "always": [
        # {"obj": None},  # VERIFY unresolved: wiki name 'Key (orange)'
    ],
}

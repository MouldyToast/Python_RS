# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Shade."""
template = "melee"
npc_ids = [6740]
max_hit = 14                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 130, "strength": 130, "defence": 130, "hitpoints": 170, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 4.2, "category": 'Shades', "masters": ['mazchna', 'vannaka']}   # wiki
xp_bonus = -97.5   # wiki
examine = 'The angry dead.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 123     # ghost_attack
block_anim = 124      # ghost_block
death_anim = 126      # ghost_death
death_anim_ticks = 1
extra_anims = {'ghost_update_normal_ready': 5530, 'ghost_update_normal_walk': 5531, 'ghost_update_normal_attack': 5532, 'ghost_update_normal_defend': 5533, 'ghost_update_normal_death': 5534, 'ghost_update_nazastarool_attack': 5535, 'ghost_update_nazastarool_defend': 5536, 'ghost_update_nazastarool_death': 5537, 'ghost_update_tendrill_attack': 5540, 'ghost_update_tendrill_defend': 5541, 'ghost_update_tendrill_death': 5542, 'ghost_update_normal_summoning': 5544, 'ghost_update_normal_despawn': 5546, 'ghost_update_fade_out_normal': 5794, 'ghost_update_fade_in_normal': 5795, 'ghost_update_thrall_spawn': 9047, 'ghost_update_tendrill_attack_merge': 10119, 'ghost_update_tendrill_attack_thrall': 11101, 'ghost_update_tendrill_death_thrall': 11595, 'ghost_update_tendrill_defend_thrall': 11744, 'ghost_update_thrall_spawn_raised': 13683}   # db — review for spec use

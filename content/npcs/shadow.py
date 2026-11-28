# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Shadow."""
template = "melee"
npc_ids = [4004]
max_hit = 13                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 40)   # wiki
stats = {"attack": 90, "strength": 120, "defence": 5, "hitpoints": 15, "magic": 90, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 30, "dcrush": 30, "dmagic": 30, "dlight": 30, "dstandard": 30, "dheavy": 30}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A shadow.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2738    # shadow_attack
block_anim = 2736     # shadow_defend
death_anim = 2739     # shadow_death
death_anim_ticks = 3
extra_anims = {'shadow_maj_severed_leg_spot': 5811, 'shadow_maj_severed_leg_human_throw': 5812}   # db — review for spec use

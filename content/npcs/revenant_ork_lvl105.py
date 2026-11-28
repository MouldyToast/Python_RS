# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Revenant ork."""
template = "ranged"
npc_ids = [7937]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 20                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'slash, ranged, magic'        # wiki
respawn = 27                   # wiki
aggressive = True             # wiki
attributes = ['undead', 'revenant']                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 99, "strength": 100, "defence": 60, "hitpoints": 105, "magic": 110, "ranged": 130}   # wiki
bonuses = {"attbns": 60, "strbns": 55, "amagic": 0, "mbns": 0, "arange": 50, "rngbns": 0, "dstab": 118, "dslash": 150, "dcrush": 146, "dmagic": 50, "dlight": 148, "dstandard": 148, "dheavy": 118}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 115.0, "category": 'Revenants, Ghosts', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
xp_bonus = 10.0   # wiki
examine = 'The ghost of an ork slain long ago.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4320    # ork_update_double_grip_attack
block_anim = 4322     # ork_update_defend
death_anim = 4321     # ork_update_death
death_anim_ticks = 8

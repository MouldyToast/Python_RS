# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Revenant dark beast."""
template = "ranged"
npc_ids = [7938]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 23                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush, ranged, magic'        # wiki
respawn = 27                   # wiki
aggressive = True             # wiki
attributes = ['undead', 'revenant']                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 93, "strength": 110, "defence": 80, "hitpoints": 140, "magic": 130, "ranged": 135}   # wiki
bonuses = {"attbns": 65, "strbns": 60, "amagic": 0, "mbns": 0, "arange": 45, "rngbns": 45, "dstab": 113, "dslash": 152, "dcrush": 155, "dmagic": 70, "dlight": 158, "dstandard": 158, "dheavy": 118}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 157.0, "category": 'Revenants, Ghosts', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
xp_bonus = 12.5   # wiki
examine = 'The ghost of a dark beast slain long ago.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2731    # dark_beast_update_attack
block_anim = 2732     # dark_beast_update_defend
death_anim = 2733     # dark_beast_update_death
death_anim_ticks = 7

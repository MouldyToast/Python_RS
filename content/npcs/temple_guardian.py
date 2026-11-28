# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Temple Guardian."""
template = "melee"
npc_ids = [7620]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 20, "strength": 20, "defence": 20, "hitpoints": 45, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 45.0, "category": 'Dogs', "masters": ['turael', 'spria', 'mazchna']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
examine = 'Looks like a big ugly dog.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 18      # dm_attack
block_anim = 19       # dm_block
death_anim = 20       # dm_death
death_anim_ticks = 2

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Fire giant."""
template = "melee"
npc_ids = [7252]
max_hit = 10                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'slash'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 100)   # wiki
stats = {"attack": 65, "strength": 65, "defence": 120, "hitpoints": 130, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 50, "strbns": 20, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 10, "dcrush": 10, "dmagic": 50, "dlight": -10, "dstandard": -10, "dheavy": -10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 133.5, "category": 'Fire Giants', "masters": ['krystilia', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 2.5   # wiki
examine = 'A very large elemental adversary.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4667    # giant_update_fire_sword_attack
block_anim = 4665     # giant_update_fire_sword_defend
death_anim = 4668     # giant_update_fire_death
death_anim_ticks = 5

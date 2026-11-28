# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Fire giant."""
template = "melee"
npc_ids = [2075, 2076, 2077, 2078, 2079, 2080, 2081, 2082, 2083, 2084]
max_hit = 11                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'slash'        # wiki
respawn = 30                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 100)   # wiki
stats = {"attack": 65, "strength": 65, "defence": 65, "hitpoints": 111, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 29, "strbns": 31, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 3, "dcrush": 2, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 111.0, "category": 'Fire Giants', "masters": ['krystilia', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'A very large elemental adversary.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4666    # giant_update_fire_attack
block_anim = 4664     # giant_update_fire_defend
death_anim = 4668     # giant_update_fire_death
death_anim_ticks = 5
extra_anims = {'giant_update_fire_sword_walk': 4661, 'giant_update_fire_sword_ready': 4663, 'giant_update_fire_sword_defend': 4665, 'giant_update_fire_sword_attack': 4667}   # db — review for spec use

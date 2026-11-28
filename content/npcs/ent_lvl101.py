# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ent."""
template = "melee"
npc_ids = [6594]
max_hit = 10                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 51                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 80, "strength": 95, "defence": 75, "hitpoints": 105, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 70, "dcrush": 70, "dmagic": 40, "dlight": 30, "dstandard": 30, "dheavy": 30}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 107.5, "category": 'Ents', "masters": ['krystilia']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 2.5   # wiki
examine = 'He ent such a bad guy.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 12506   # npc_ent_attack_01
block_anim = 12504    # npc_ent_defend_01
death_anim = 12508    # npc_ent_death_01
death_anim_ticks = 3
extra_anims = {'npc_ent_stump_spawn_to_idle': 10528, 'npc_ent_stump_spawn': 10530, 'npc_ent_defend_02': 12505, 'npc_ent_attack_02': 12507}   # db — review for spec use

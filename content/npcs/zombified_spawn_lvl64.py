# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zombified Spawn."""
template = "melee"
npc_ids = [8063]
max_hit = 60                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 82, "strength": 82, "defence": 6, "hitpoints": 38, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 3, "dslash": 3, "dcrush": 3, "dmagic": -100, "dlight": 3, "dstandard": 3, "dheavy": 3}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Nasty looking thing.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7890    # ds2_spawn_attack
block_anim = 7889     # ds2_spawn_defend
death_anim = 7891     # ds2_spawn_death
death_anim_ticks = 2

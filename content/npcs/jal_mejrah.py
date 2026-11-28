# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jal-MejRah."""
template = "ranged"
npc_ids = [7692]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 19                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 0, "strength": 0, "defence": 55, "hitpoints": 25, "magic": 120, "ranged": 120}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 30, "rngbns": 30, "dstab": 30, "dslash": 30, "dcrush": 30, "dmagic": -20, "dlight": 45, "dstandard": 45, "dheavy": 45}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 25.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A dangerous flying creature.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7578    # jalmejrah_attack
block_anim = 7579     # jalmejrah_defend
death_anim = 7580     # jalmejrah_death
death_anim_ticks = 2

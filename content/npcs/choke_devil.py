# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Choke devil."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7404]
max_hit = 24                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged melee'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 25)   # wiki
stats = {"attack": 260, "strength": 230, "defence": 120, "hitpoints": 300, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 3000.0, "category": 'Dust Devils', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Hold your breath!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1557    # dustdevil_attack
block_anim = 1555     # dustdevil_defend
death_anim = 1558     # dustdevil_death
death_anim_ticks = 1

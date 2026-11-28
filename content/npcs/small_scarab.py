# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Small scarab."""
template = "melee"
npc_ids = [14126]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 55, "strength": 1, "defence": 55, "hitpoints": 40, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 40.0, "category": 'Scabarites', "masters": ['nieve']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'This dung beetle has mistaken you for its staple diet.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 11781   # mom2_scarab_attack
block_anim = 11782    # mom2_scarab_defend
death_anim = 11783    # mom2_scarab_death
death_anim_ticks = 5

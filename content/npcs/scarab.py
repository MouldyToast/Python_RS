# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Scarab."""
template = "ranged"
npc_ids = [11697]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = ['amascutnpc']                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 20, "strength": 32, "defence": 28, "hitpoints": 12, "magic": 1, "ranged": 50}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 150, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "This isn't really the most convenient time to be under attack!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9587    # npc_scarab_attack
block_anim = 9586     # npc_scarab_idle (idle fallback)
death_anim = 9590     # npc_scarab_death
attack_sounds = ['synth_6439', 'synth_6450']
death_sounds = ['synth_6423', 'synth_6424', 'synth_6428']
extra_anims = {'npc_scarab_ranged_attack': 9588, 'npc_scarab_spawn': 9589, 'npc_scarab_flying_attack': 9594, 'npc_scarab_flying_spawn': 9596, 'npc_scarab_flying_death': 9597, 'npc_scarab_flying_death02': 9598, 'npc_scarab_flying_death03': 9599}   # db — review for spec use

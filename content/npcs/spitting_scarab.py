# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spitting Scarab."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [11725]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 10                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = ['amascutnpc']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 1, "strength": 80, "defence": 80, "hitpoints": 40, "magic": 100, "ranged": 95}   # wiki
bonuses = {"attbns": 0, "strbns": 55, "amagic": 250, "mbns": 65, "arange": 350, "rngbns": 0, "dstab": 15, "dslash": 250, "dcrush": 30, "dmagic": 250, "dlight": 125, "dstandard": 125, "dheavy": 125}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
examine = "One of Kephri's false children."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9587    # npc_scarab_attack
block_anim = 9586     # npc_scarab_idle (idle fallback)
death_anim = 9590     # npc_scarab_death
attack_sounds = ['synth_6439', 'synth_6450']
death_sounds = ['synth_6423', 'synth_6424', 'synth_6428']
extra_anims = {'npc_scarab_ranged_attack': 9588, 'npc_scarab_spawn': 9589, 'npc_scarab_flying_attack': 9594, 'npc_scarab_flying_spawn': 9596, 'npc_scarab_flying_death': 9597, 'npc_scarab_flying_death02': 9598, 'npc_scarab_flying_death03': 9599}   # db — review for spec use

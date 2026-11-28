# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Reanimated TzHaar."""
template = "melee"
npc_ids = [7035]
max_hit = 15                    # wiki
attack_rate = 5                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 120, "strength": 140, "defence": 120, "hitpoints": 35, "magic": 40, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 35.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
examine = 'This creature has been dragged back from the grave.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2609    # thzaar_unarmed_attack
block_anim = 2605     # thzaar_parry
death_anim = 2607     # thzaar_death
death_anim_ticks = 2
extra_anims = {'thzaar_staff_parry': 2606, 'thzaar_staff_death': 2608, 'thzaar_armed_attack': 2610, 'thzaar_ring_attack': 2611, 'thzaar_staff_attack': 2612, 'thzaar_magic_attack': 2613}   # db — review for spec use

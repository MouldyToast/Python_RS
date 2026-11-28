# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Crocodile."""
template = "melee"
npc_ids = [11705]
max_hit = 18                    # wiki
attack_rate = 7                # cache param_14
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = ['amascutnpc']                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 150, "strength": 60, "defence": 100, "hitpoints": 30, "magic": 30, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 100, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 150, "dslash": 350, "dcrush": 350, "dmagic": 5, "dlight": 150, "dstandard": 150, "dheavy": 150}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Never smile at a...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2039    # croc_attack
block_anim = 2035     # croc_parry
death_anim = 2038     # croc_death
death_anim_ticks = 1
extra_anims = {'croc_attack_merge': 9804}   # db — review for spec use

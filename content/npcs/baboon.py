# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Baboon."""
template = "ranged"
npc_ids = [11781]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = ['amascutnpc']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 0, "strength": 0, "defence": 50, "hitpoints": 10, "magic": 50, "ranged": 80}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 80, "rngbns": 20, "dstab": 10, "dslash": 50, "dcrush": 50, "dmagic": 50, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'An undead baboon.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9742    # npc_mandrill_attack_melee
block_anim = 9741     # npc_mandrill_idle (idle fallback)
attack_sounds = ['synth_6009', 'synth_5984', 'synth_6004']
extra_anims = {'npc_mandrill_attack_ranged_01': 9744, 'npc_mandrill_attack_ranged_02': 9745, 'npc_mandrill_attack_magic': 9746, 'npc_mandrill_attack_magic_02': 9747, 'npc_mandrill_attack_special_jump01': 9748, 'npc_mandrill_attack_special_ranged01': 9749, 'npc_mandrill_attack_special_idle01': 9750, 'npc_mandrill_attack_special_end01': 9751, 'npc_mandrill_spawn01': 9752, 'npc_mandrill_spawn02': 9753}   # db — review for spec use

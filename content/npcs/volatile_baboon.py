# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Volatile Baboon — spell caster."""
template = "spell_caster"
npc_ids = [11716]
spell = "fire_strike"          # inferred: wiki max_hit=7        VERIFY
max_hit = 7                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'none'        # wiki
aggressive = True             # wiki
attributes = ['amascutnpc']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 60, "strength": 60, "defence": 20, "hitpoints": 8, "magic": 60, "ranged": 60}   # wiki
bonuses = {"attbns": 25, "strbns": 0, "amagic": 25, "mbns": 0, "arange": 25, "rngbns": 0, "dstab": 900, "dslash": 900, "dcrush": 900, "dmagic": -60, "dlight": -50, "dstandard": -50, "dheavy": -50}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'An undead volatile baboon.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9742    # npc_mandrill_attack_melee
block_anim = 9741     # npc_mandrill_idle (idle fallback)
attack_sounds = ['synth_6009', 'synth_5984', 'synth_6004']
extra_anims = {'npc_mandrill_attack_ranged_01': 9744, 'npc_mandrill_attack_ranged_02': 9745, 'npc_mandrill_attack_magic': 9746, 'npc_mandrill_attack_magic_02': 9747, 'npc_mandrill_attack_special_jump01': 9748, 'npc_mandrill_attack_special_ranged01': 9749, 'npc_mandrill_attack_special_idle01': 9750, 'npc_mandrill_attack_special_end01': 9751, 'npc_mandrill_spawn01': 9752, 'npc_mandrill_spawn02': 9753}   # db — review for spec use

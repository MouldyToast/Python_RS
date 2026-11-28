# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Amoxliatl — spell caster."""
template = "spell_caster"
npc_ids = [13685]
spell = "fire_wave"          # inferred: cb=263        VERIFY
attack_rate = 8                # cache param_14
attack_style = 'magic'        # wiki
respawn = 29                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 30)   # wiki
stats = {"attack": 0, "strength": 0, "defence": 80, "hitpoints": 520, "magic": 170, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 160, "mbns": 15, "arange": 0, "rngbns": 0, "dstab": 100, "dslash": 100, "dcrush": 40, "dmagic": 100, "dlight": 200, "dstandard": 200, "dheavy": 200}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 546.0, "category": 'Lesser Nagua', "masters": ['chaeldar', 'konar']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 5.0   # wiki
examine = 'A powerful frost nagua.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 11530   # amoxliatl_attack
block_anim = 11528    # amoxliatl_idle (idle fallback)
death_anim = 11532    # amoxliatl_death
attack_sounds = ['synth_9715', 'synth_9712', 'synth_9725']
death_sounds = ['synth_9714']
extra_anims = {'amoxliatl_spawn': 11527, 'amoxliatl_pet_attack': 11535, 'amoxliatl_unstable_ice_spawn': 11536}   # db — review for spec use

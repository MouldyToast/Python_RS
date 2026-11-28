# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Arcane Scarab — spell caster."""
template = "spell_caster"
npc_ids = [11726]
spell = "fire_wave"          # inferred: wiki max_hit=22        VERIFY
max_hit = 22                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = ['amascutnpc']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 75, "strength": 80, "defence": 80, "hitpoints": 40, "magic": 100, "ranged": 95}   # wiki
bonuses = {"attbns": 0, "strbns": 55, "amagic": 250, "mbns": 65, "arange": 350, "rngbns": 0, "dstab": 15, "dslash": 250, "dcrush": 30, "dmagic": 75, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "One of Kephri's false children."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9594    # npc_scarab_flying_attack
block_anim = 9594     # npc_scarab_flying_attack (idle fallback)
death_anim = 9597     # npc_scarab_flying_death
attack_sounds = ['synth_6447']
death_sounds = ['synth_6423', 'synth_6424']
extra_anims = {'npc_scarab_flying_spawn': 9596, 'npc_scarab_flying_death02': 9598, 'npc_scarab_flying_death03': 9599}   # db — review for spec use

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Agile Scarab."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [11727]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 5                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = ['amascutnpc']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 60, "strength": 20, "defence": 5, "hitpoints": 30, "magic": 30, "ranged": 40}   # wiki
bonuses = {"attbns": 0, "strbns": 25, "amagic": 150, "mbns": 25, "arange": 150, "rngbns": 5, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A tiny annoying scarab.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9594    # npc_scarab_flying_attack
block_anim = 9592     # npc_scarab_flying_idle (idle fallback)
death_anim = 9597     # npc_scarab_flying_death
attack_sounds = ['synth_6447']
death_sounds = ['synth_6423', 'synth_6424']
extra_anims = {'npc_scarab_flying_spawn': 9596, 'npc_scarab_flying_death02': 9598, 'npc_scarab_flying_death03': 9599}   # db — review for spec use

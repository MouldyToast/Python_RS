# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Minotaur — spell caster."""
template = "spell_caster"
npc_ids = [13815]
spell = "water_blast"          # inferred: wiki max_hit=14        VERIFY
max_hit = 14                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'melee, magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 140, "strength": 110, "defence": 100, "hitpoints": 240, "magic": 100, "ranged": 0}   # wiki
bonuses = {"attbns": 60, "strbns": 10, "amagic": 300, "mbns": 5, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 20, "dcrush": 50, "dmagic": 80, "dlight": 140, "dstandard": 140, "dheavy": 140}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 5.0   # wiki
examine = "The least milkable cow I've ever seen."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 11584   # mag_minotaur_melee
block_anim = 11581    # mag_minotaur_idle (idle fallback)
death_anim = 11587    # mag_minotaur_death
death_anim_ticks = 3
attack_sounds = ['synth_8044']
death_sounds = ['synth_8033', 'synth_8036', 'synth_8039', 'synth_8040']
extra_anims = {'mag_minotaur_magic': 11585}   # db — review for spec use

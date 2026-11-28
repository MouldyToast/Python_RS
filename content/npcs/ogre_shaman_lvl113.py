# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ogre shaman — spell caster."""
template = "spell_caster"
npc_ids = [4383, 4387, 4389, 4391, 4393, 4395]
spell = "fire_wave"          # inferred: wiki max_hit=30        VERIFY
max_hit = 30                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
respawn = 51                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 1, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Seems intelligent... for an ogre.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 359     # ogre_attack
block_anim = 360      # ogre_block
death_anim = 361      # ogre_death
death_anim_ticks = 3
extra_anims = {'ogre_fake_death': 2090, 'ogre_breath': 2101}   # db — review for spec use

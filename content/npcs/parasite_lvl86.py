# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Parasite — spell caster."""
template = "spell_caster"
npc_ids = [9452]
spell = "fire_bolt"          # inferred: wiki max_hit=12        VERIFY
max_hit = 12                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged, magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 60, "hitpoints": 80, "magic": 60, "ranged": 60}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 20, "mbns": 46, "arange": 20, "rngbns": 46, "dstab": 60, "dslash": 80, "dcrush": 20, "dmagic": 120, "dlight": 120, "dstandard": 120, "dheavy": 120}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A fully grown parasite.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8555    # nightmare_parasite_attack_magic
block_anim = 8553     # nightmare_parasite_idle (idle fallback)
death_anim = 8559     # nightmare_parasite_death
death_anim_ticks = 3
extra_anims = {'nightmare_parasite_attack_ranged': 8554, 'nightmare_parasite_vomit_spotanim': 8558, 'nightmare_parasite_spawn': 8560, 'nightmare_parasite_attack_ranged_merge': 9807}   # db — review for spec use

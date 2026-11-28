# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Mutant tarn."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [6477]
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 40, "strength": 80, "defence": 40, "hitpoints": 80, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 50, "dcrush": 50, "dmagic": 50, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
examine = 'I preferred him when he was human.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5617    # lotr_tarn_razorlor_mutant_attack
block_anim = 5618     # lotr_tarn_razorlor_mutant_defend
death_anim = 5619     # lotr_tarn_razorlor_mutant_death
death_anim_ticks = 6

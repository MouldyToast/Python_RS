# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ancient Guardian."""
template = "melee"
npc_ids = [10654]
max_hit = 7                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 25, "strength": 33, "defence": 25, "hitpoints": 40, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 20, "strbns": 50, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 40, "dslash": 40, "dcrush": 0, "dmagic": 5, "dlight": 30, "dstandard": 30, "dheavy": 30}   # wiki (cache params win at runtime until file-first refactor)
examine = 'The guardian of this ancient ruin.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8942    # ancient_guardian_attack_melee
block_anim = 8941     # ancient_guardian_idle (idle fallback)
death_anim = 8943     # ancient_guardian_death
death_anim_ticks = 7
extra_anims = {'ancient_guardian_attack_melee_variation': 8946}   # db — review for spec use

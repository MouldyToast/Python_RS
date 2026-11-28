# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Avatar of Creation."""
template = "melee"
npc_ids = [10531]
max_hit = 54                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 160, "strength": 320, "defence": 10, "hitpoints": 1500, "magic": 10, "ranged": 0}   # wiki
bonuses = {"attbns": 160, "strbns": 42, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 20, "dmagic": 20, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 0.0}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A being of unsurpassed vitality.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8844    # snp_nature_boss_attack
block_anim = 8842     # snp_nature_boss_ready (idle fallback)
death_anim = 8845     # snp_nature_boss_death
death_anim_ticks = 6

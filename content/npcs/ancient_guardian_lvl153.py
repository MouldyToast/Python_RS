# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ancient Guardian."""
template = "melee"
npc_ids = [12336, 12337]
max_hit = 12                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 180, "strength": 110, "defence": 100, "hitpoints": 100, "magic": 100, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 40, "dcrush": 20, "dmagic": 10, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'The guardian of this ancient ruin.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10402   # npc_ancient_guardian01_zaros01_attack_melee01
block_anim = 10401    # npc_ancient_guardian01_zaros01_idle01 (idle fallback)
death_anim = 10404    # npc_ancient_guardian01_zaros01_death01
death_anim_ticks = 7
extra_anims = {'npc_ancient_guardian01_zaros01_attack_melee02': 10403}   # db — review for spec use

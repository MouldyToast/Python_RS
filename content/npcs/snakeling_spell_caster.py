# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Snakeling — spell caster."""
template = "spell_caster"
npc_ids = [2046, 15163]
spell = "wind_blast"          # inferred: wiki max_hit=13        VERIFY
max_hit = 13                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 1, "magic": 185, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 80, "mbns": -20, "arange": 0, "rngbns": 0, "dstab": -40, "dslash": -40, "dcrush": -40, "dmagic": -40, "dlight": -40, "dstandard": -40, "dheavy": -40}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
examine = 'Spawn of Zulrah.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1741    # snakeboss_pet_attack
block_anim = 1742     # snakeboss_pet_defend
death_anim = 2408     # snakeboss_pet_death
death_anim_ticks = 2
extra_anims = {'snakeboss_pet_spawn': 2413}   # db — review for spec use

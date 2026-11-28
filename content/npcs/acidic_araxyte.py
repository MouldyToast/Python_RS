# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Acidic Araxyte."""
template = "ranged"
npc_ids = [13675]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 15                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 150, "strength": 120, "defence": 50, "hitpoints": 58, "magic": 1, "ranged": 60}   # wiki
bonuses = {"attbns": 180, "strbns": 12, "amagic": 0, "mbns": 0, "arange": 450, "rngbns": 0, "dstab": 25, "dslash": 25, "dcrush": 25, "dmagic": -10, "dlight": 25, "dstandard": 25, "dheavy": 25}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 58.0, "category": 'Spiders, Araxytes', "masters": ['turael', 'spria', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
xp_bonus = 7.5   # wiki
examine = 'A colourful spider.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9140    # npc_araxyte01_attack
block_anim = 9137     # npc_araxyte01_idle (idle fallback)
death_anim = 9141     # npc_araxyte01_death
death_anim_ticks = 4
death_sounds = ['synth_9371', 'synth_9370']

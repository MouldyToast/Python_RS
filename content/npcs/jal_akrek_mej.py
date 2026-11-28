# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jal-AkRek-Mej — spell caster."""
template = "spell_caster"
npc_ids = [7694]
spell = "wind_wave"          # inferred: wiki max_hit=18        VERIFY
max_hit = 18                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 95, "hitpoints": 15, "magic": 120, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 25, "mbns": 25, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 25, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 15.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "It might be smaller, but I still don't want to be near that thing."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7581    # jalak_attack_magic
block_anim = 7585     # jalak_defend
death_anim = 7584     # jalak_death
death_anim_ticks = 2
extra_anims = {'jalak_attack_melee': 7582, 'jalak_attack_ranged': 7583}   # db — review for spec use

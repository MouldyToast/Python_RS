# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jal-Ak — spell caster."""
template = "spell_caster"
npc_ids = [7693]
spell = "fire_wave"          # inferred: wiki max_hit=29        VERIFY
max_hit = 29                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'ranged, magic, crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 160, "strength": 160, "defence": 95, "hitpoints": 40, "magic": 160, "ranged": 160}   # wiki
bonuses = {"attbns": 0, "strbns": 45, "amagic": 45, "mbns": 45, "arange": 45, "rngbns": 45, "dstab": 25, "dslash": 25, "dcrush": 25, "dmagic": 25, "dlight": 25, "dstandard": 25, "dheavy": 25}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 40.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 2.5   # wiki
examine = 'Slow and powerful. It seems to use its attacks wisely.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7581    # jalak_attack_magic
block_anim = 7585     # jalak_defend
death_anim = 7584     # jalak_death
death_anim_ticks = 2
extra_anims = {'jalak_attack_melee': 7582, 'jalak_attack_ranged': 7583}   # db — review for spec use

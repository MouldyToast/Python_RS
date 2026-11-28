# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jal-Zek — spell caster."""
template = "spell_caster"
npc_ids = [7699, 7703]
spell = "fire_wave"          # inferred: cb=490        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'magic, stab'        # wiki
# max_hit above is first of wiki "70 (Magic), 52 (Melee)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 370, "strength": 510, "defence": 260, "hitpoints": 220, "magic": 300, "ranged": 510}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 80, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 220.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'Goodness, gracious, great balls of fire!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7610    # jalakxil_attack_magic
block_anim = 7585     # jalak_defend
death_anim = 7613     # jalakxil_death
death_anim_ticks = 2
extra_anims = {'jalakxil_attack_melee': 7612}   # db — review for spec use

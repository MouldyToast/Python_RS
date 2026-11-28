# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""TzTok-Jad-Rek."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [15557]
attack_rate = 8                # wiki attack_speed
attack_style = 'stab, magic, ranged'        # wiki
# max_hit above is first of wiki "25 (Melee), ?" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 160, "strength": 240, "defence": 25, "hitpoints": 200, "magic": 250, "ranged": 250}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'TzHaar', "masters": ['<!-- if not a slayer monster', 'remove this parameter -->']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'This is going to hurt... Slightly.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2655    # lordmagmus_attack
block_anim = 2653     # lordmagmus_defend
death_anim = 2654     # lordmagmus_death
death_anim_ticks = 5
extra_anims = {'lordmagmus_smash': 2652, 'lordmagmus_fire': 2656}   # db — review for spec use

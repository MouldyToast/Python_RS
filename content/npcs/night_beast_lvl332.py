# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Night beast."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [12459]
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, magic'        # wiki
# max_hit above is first of wiki "30 (Melee), ? (Magic)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 270, "strength": 290, "hitpoints": 500, "magic": 300, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 75, "dslash": 80, "dlight": 100, "dstandard": 100, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Dark Beasts', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "I don't want to ever visit that darker dimension..."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2731    # dark_beast_update_attack
block_anim = 2732     # dark_beast_update_defend
death_anim = 2733     # dark_beast_update_death
death_anim_ticks = 7

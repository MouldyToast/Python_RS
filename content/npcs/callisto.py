# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Callisto."""
template = "melee"
npc_ids = [6503]
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
# max_hit above is first of wiki "50 (Crush), 60 (Special)" (multi-style)   VERIFY
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 350, "strength": 370, "defence": 440, "hitpoints": 255, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 135, "dslash": 104, "dcrush": 175, "dmagic": 900, "dlight": 230, "dstandard": 230, "dheavy": 230}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 312.0, "category": 'Bears, Bosses', "masters": ['turael', 'spria', 'krystilia', 'mazchna', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 22.5   # wiki
examine = "I wouldn't want to eat his Porridge."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4925    # bear_rework_attack
block_anim = 4927     # bear_rework_defend
death_anim = 4929     # bear_rework_death
death_anim_ticks = 3
extra_anims = {'bear_rework_cub_attack': 4926, 'bear_rework_cub_defend': 4928, 'bear_rework_cub_death': 4930}   # db — review for spec use

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Angry bear."""
template = "melee"
npc_ids = [1060]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 37, "strength": 38, "defence": 38, "hitpoints": 200, "magic": 1, "ranged": 1}   # wiki
bonuses = {"strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = -100.0   # wiki
examine = 'He looks a little on the cross side!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4925    # bear_rework_attack
block_anim = 4927     # bear_rework_defend
death_anim = 4929     # bear_rework_death
death_anim_ticks = 3
extra_anims = {'bear_rework_cub_attack': 4926, 'bear_rework_cub_defend': 4928, 'bear_rework_cub_death': 4930}   # db — review for spec use

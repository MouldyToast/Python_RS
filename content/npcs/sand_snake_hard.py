# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Sand Snake (hard)."""
template = "melee"
npc_ids = [7894]
max_hit = 15                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 180, "strength": 140, "defence": 20, "hitpoints": 180, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "Doesn't look friendly."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3538    # royal_sea_snake_attack
block_anim = 3539     # royal_sea_snake_defend
death_anim = 3540     # royal_sea_snake_death
death_anim_ticks = 4
extra_anims = {'royal_sea_snake_mother_defend': 4038, 'royal_sea_snake_mother_death': 4039, 'royal_sea_snake_mother_attack': 4040, 'royal_sea_snake_mother_ranged_attack': 4041}   # db — review for spec use

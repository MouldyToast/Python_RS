# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spiritual ranger."""
template = "ranged"
npc_ids = [3167]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 16                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'ranged'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 130, "hitpoints": 89, "magic": 1, "ranged": 150}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 17, "dslash": 16, "dcrush": 8, "dmagic": 35, "dlight": 41, "dstandard": 41, "dheavy": 41}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 120.0, "category": 'Spiritual Creatures', "masters": ['krystilia', 'vannaka', 'chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
examine = "Armadyl's favourite servant."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6956    # godwars_armadyl_spear_attack
block_anim = 6958     # godwars_armadyl_defend
death_anim = 6959     # godwars_armadyl_death
death_anim_ticks = 6
extra_anims = {'godwars_armadyl_cannon_attack': 6955, 'godwars_armadyl_sword_attack': 6957, 'godwars_armadyl_spear_travel_spotanim': 6960, 'godwars_armadyl_axe_travel_spotanim': 6961, 'godwars_armadyl_bolt_attack_spotanim': 6962, 'godwars_armadyl_bolt_attack_projanim': 6963, 'godwars_armadyl_bolt_hit_spotanim': 6964, 'godwars_armadyl_avatar_defend': 6978, 'godwars_armadyl_avatar_death': 6979, 'godwars_armadyl_avatar_wind_attack': 6980, 'godwars_armadyl_avatar_claw_attack': 6981}   # db — review for spec use

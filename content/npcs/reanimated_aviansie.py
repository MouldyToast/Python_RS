# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Reanimated aviansie."""
template = "melee"
npc_ids = [7037]
max_hit = 1                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 71, "strength": 1, "defence": 70, "hitpoints": 35, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 35.0, "category": 'Aviansie', "masters": ['krystilia', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'This creature has been dragged back from the grave.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6956    # godwars_armadyl_spear_attack
block_anim = 6958     # godwars_armadyl_defend
death_anim = 6959     # godwars_armadyl_death
death_anim_ticks = 6
extra_anims = {'godwars_armadyl_cannon_attack': 6955, 'godwars_armadyl_sword_attack': 6957, 'godwars_armadyl_spear_travel_spotanim': 6960, 'godwars_armadyl_axe_travel_spotanim': 6961, 'godwars_armadyl_bolt_attack_spotanim': 6962, 'godwars_armadyl_bolt_attack_projanim': 6963, 'godwars_armadyl_bolt_hit_spotanim': 6964, 'godwars_armadyl_avatar_defend': 6978, 'godwars_armadyl_avatar_death': 6979, 'godwars_armadyl_avatar_wind_attack': 6980, 'godwars_armadyl_avatar_claw_attack': 6981}   # db — review for spec use

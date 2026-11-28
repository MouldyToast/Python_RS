# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Revenant goblin — spell caster."""
template = "spell_caster"
npc_ids = [7931]
spell = "water_strike"          # inferred: wiki max_hit=3        VERIFY
max_hit = 3                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush, ranged, magic'        # wiki
respawn = 83                   # wiki
aggressive = True             # wiki
attributes = ['undead', 'revenant']                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 13, "strength": 14, "defence": 14, "hitpoints": 14, "magic": 12, "ranged": 15}   # wiki
bonuses = {"attbns": 6, "strbns": 8, "amagic": 37, "mbns": 12, "arange": 21, "rngbns": 12, "dstab": 25, "dslash": 28, "dcrush": 31, "dmagic": 1, "dlight": 31, "dstandard": 31, "dheavy": 31}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 14.0, "category": 'Revenants, Ghosts', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
examine = 'The ghost of a goblin slain long ago.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6188    # slice_surface_goblin_squat_attack_spear
block_anim = 6183     # slice_surface_goblin_defend
death_anim = 6182     # slice_surface_goblin_death
death_anim_ticks = 3
extra_anims = {'slice_surface_goblin_squat_unarmed_attack': 6184, 'slice_surface_goblin_squat_ready_spear': 6186, 'slice_surface_goblin_squat_walk_spear': 6187, 'slice_surface_goblin_squat_spear_attack_shield': 6199, 'slice_surface_goblin_squat_shield_spear_ready': 6200}   # db — review for spec use

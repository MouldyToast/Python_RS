# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bird."""
template = "melee"
npc_ids = [5241, 10541]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 5                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 25)   # wiki
stats = {"attack": 5, "strength": 5, "defence": 5, "hitpoints": 5, "magic": 5, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 5.0, "category": 'Birds', "masters": ['turael', 'spria']}   # wiki
examine = "It's a brightly coloured bird of the jungle. It flies very quickly."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6775    # bird_flying_update_attack
block_anim = 6776     # bird_flying_update_defend
death_anim = 6777     # bird_flying_update_death
death_anim_ticks = 7
extra_anims = {'bird_flying_update_death_large_bird': 6778, 'bird_flying_update_death_medium_bird': 6779, 'bird_flying_update_attack_merge': 11757}   # db — review for spec use

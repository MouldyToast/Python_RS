# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Reanimated hellhound."""
template = "melee"
npc_ids = [11463]
max_hit = 11                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 105, "strength": 104, "defence": 102, "hitpoints": 35, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 35.0, "category": 'Hellhounds', "masters": ['krystilia', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'This creature has been dragged back from the grave.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6562    # dog_update_small_dog_attack
block_anim = 6561     # dog_update_small_dog_ready (idle fallback)

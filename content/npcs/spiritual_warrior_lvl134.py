# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spiritual warrior."""
template = "melee"
npc_ids = [2243]
max_hit = 16                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 116, "strength": 120, "defence": 100, "hitpoints": 131, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 29, "strbns": 13, "amagic": 0, "mbns": 0, "arange": 110, "rngbns": 0, "dstab": 12, "dslash": 14, "dcrush": 13, "dmagic": 5, "dlight": 13, "dstandard": 13, "dheavy": 13}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 135.0, "category": 'Spiritual Creatures', "masters": ['krystilia', 'vannaka', 'chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
xp_bonus = 2.5   # wiki
examine = 'A true servant of Bandos.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4320    # ork_update_double_grip_attack
block_anim = 4322     # ork_update_defend
death_anim = 4321     # ork_update_death
death_anim_ticks = 8

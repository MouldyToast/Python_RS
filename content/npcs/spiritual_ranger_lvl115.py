# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spiritual ranger."""
template = "ranged"
npc_ids = [2242]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 13                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'ranged'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 96, "hitpoints": 131, "magic": 1, "ranged": 121}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 12, "dslash": 14, "dcrush": 13, "dmagic": 5, "dlight": 13, "dstandard": 13, "dheavy": 13}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 131.0, "category": 'Spiritual Creatures', "masters": ['krystilia', 'vannaka', 'chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
examine = 'The spirit of a ranger, serving Bandos beyond death.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4320    # ork_update_double_grip_attack
block_anim = 4322     # ork_update_defend
death_anim = 4321     # ork_update_death
death_anim_ticks = 8

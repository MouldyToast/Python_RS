# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spiritual mage — spell caster."""
template = "spell_caster"
npc_ids = [2244]
spell = "wind_wave"          # inferred: wiki max_hit=17        VERIFY
max_hit = 17                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 103, "hitpoints": 106, "magic": 142, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 12, "dslash": 14, "dcrush": 13, "dmagic": 35, "dlight": 13, "dstandard": 13, "dheavy": 13}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 106.0, "category": 'Spiritual Creatures', "masters": ['krystilia', 'vannaka', 'chaeldar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
xp_bonus = 10.0   # wiki
examine = "One of Bandos's chosen."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4320    # ork_update_double_grip_attack
block_anim = 4322     # ork_update_defend
death_anim = 4321     # ork_update_death
death_anim_ticks = 8

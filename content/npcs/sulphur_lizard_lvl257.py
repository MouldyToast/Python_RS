# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Sulphur Lizard."""
template = "melee"
npc_ids = [12458]
max_hit = 21                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 150, "strength": 200, "defence": 75, "hitpoints": 500, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 15, "dslash": 25, "dcrush": 25, "dmagic": 0, "dlight": 15, "dstandard": 15, "dheavy": 15}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Lizards', "masters": ['turael', 'spria', 'mazchna', 'vannaka', 'chaeldar']}   # wiki
examine = 'A cold-blooded creature, partial to warmth.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8283    # sulphur_lizard_melee
block_anim = 8282     # sulphur_lizard_ready (idle fallback)
death_anim = 8284     # sulphur_lizard_death
death_anim_ticks = 8

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Hobgoblin."""
template = "melee"
npc_ids = [132]
max_hit = 6                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 45, "strength": 43, "defence": 43, "hitpoints": 62, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 8, "strbns": 10, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 1, "dslash": 1, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = "He doesn't look very welcoming."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 163     # hobgoblin_attack
block_anim = 165      # hobgoblin_block
death_anim = 167      # hobgoblin_death
death_anim_ticks = 1
extra_anims = {'hobgoblin_attackunarmed': 164, 'hobgoblin_spear_attack': 4784}   # db — review for spec use

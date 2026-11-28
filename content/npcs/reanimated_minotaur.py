# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Reanimated minotaur."""
template = "melee"
npc_ids = [7021]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 12, "strength": 10, "defence": 10, "hitpoints": 10, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -21, "dslash": -21, "dcrush": -21, "dmagic": -21, "dlight": -21, "dstandard": -21, "dheavy": -21}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 5.0, "category": 'Minotaurs', "masters": ['turael', 'spria']}   # wiki
examine = 'This creature has been dragged back from the grave.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4266    # mino_attack
block_anim = 4267     # mino_parry
death_anim = 4265     # mino_death
death_anim_ticks = 2

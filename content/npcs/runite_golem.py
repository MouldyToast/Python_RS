# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Runite Golem."""
template = "melee"
npc_ids = [6600]
max_hit = 16                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 500                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 60)   # wiki
stats = {"attack": 140, "strength": 150, "defence": 165, "hitpoints": 120, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = "Runite that's come alive!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 153     # golem_attack
block_anim = 154      # golem_block
death_anim = 156      # golem_death
death_anim_ticks = 1
extra_anims = {'golem_ranged_attack': 5347, 'golem_rock_projectile_spotanim': 5348}   # db — review for spec use

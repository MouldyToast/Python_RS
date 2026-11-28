# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Revenant demon — spell caster."""
template = "spell_caster"
npc_ids = [7936]
spell = "earth_blast"          # inferred: wiki max_hit=15        VERIFY
max_hit = 15                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush, ranged, magic'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = ['undead', 'revenant']                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 83, "strength": 76, "defence": 80, "hitpoints": 80, "magic": 120, "ranged": 80}   # wiki
bonuses = {"attbns": 30, "strbns": 50, "amagic": 50, "mbns": 24, "arange": 40, "rngbns": 30, "dstab": 124, "dslash": 118, "dcrush": 130, "dmagic": 85, "dlight": 90, "dstandard": 90, "dheavy": 90}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 86.0, "category": 'Revenants, Ghosts', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
xp_bonus = 7.5   # wiki
examine = 'The ghost of a demon slain long ago.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 64      # demon_attack
block_anim = 65       # demon_block
death_anim = 67       # demon_death
death_anim_ticks = 6
extra_anims = {'demon_death_greater': 68, 'demon_spawn_fly': 1539, 'demon_spawn_attack': 1540, 'demon_spawn_death': 1541, 'demon_spawn_parry': 1542, 'demon_spawn_spotanim': 1543, 'demon_update_fireball_spotanim': 4631, 'demon_attack_greater': 4644, 'demon_update_defend': 4676, 'demon_update_death': 4677, 'demon_update_attack': 4678, 'demon_update_attack_greater': 4679, 'demon_update_attack_lesser': 4680}   # db — review for spec use

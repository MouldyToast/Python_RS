# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Kolodion — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [1609]
spell = "fire_wave"          # inferred: wiki max_hit=20        VERIFY
max_hit = 20                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 85, "strength": 98, "defence": 105, "hitpoints": 107, "magic": 400, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 107.0, "category": 'Black Demons', "masters": ['krystilia', 'chaeldar', 'nieve', 'duradel']}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
examine = "He's a shape-shifter."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 64      # demon_attack
block_anim = 65       # demon_block
death_anim = 67       # demon_death
death_anim_ticks = 6
extra_anims = {'demon_death_greater': 68, 'demon_spawn_fly': 1539, 'demon_spawn_attack': 1540, 'demon_spawn_death': 1541, 'demon_spawn_parry': 1542, 'demon_spawn_spotanim': 1543, 'demon_update_fireball_spotanim': 4631, 'demon_attack_greater': 4644, 'demon_update_defend': 4676, 'demon_update_death': 4677, 'demon_update_attack': 4678, 'demon_update_attack_greater': 4679, 'demon_update_attack_lesser': 4680}   # db — review for spec use

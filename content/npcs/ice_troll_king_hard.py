# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ice Troll King (hard)."""
template = "melee"
npc_ids = [6294]
max_hit = 40                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 35)   # wiki
stats = {"attack": 200, "strength": 200, "defence": 80, "hitpoints": 255, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 60, "strbns": 60, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 45, "dslash": 45, "dcrush": 45, "dmagic": 2000, "dlight": 2000, "dstandard": 2000, "dheavy": 2000}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 287.0, "category": 'Trolls', "masters": ['vannaka', 'chaeldar', 'nieve', 'duradel']}   # wiki
xp_bonus = 12.5   # wiki
examine = 'An impressive-looking troll.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 284     # troll_attack
block_anim = 285      # troll_block
death_anim = 287      # troll_death
death_anim_ticks = 1
extra_anims = {'troll_ready_sword': 925, 'troll_walk_sword': 1140, 'troll_rock_throw': 1142, 'troll_treetrunk_attack': 1158, 'troll_rock_throw_lefthand': 1488}   # db — review for spec use

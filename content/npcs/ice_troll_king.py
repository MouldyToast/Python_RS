# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ice Troll King."""
template = "melee"
npc_ids = [5822, 6356]
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, magic, ranged'        # wiki
# max_hit above is first of wiki "21 (melee), 16 (special), 11 (Magic), 7 (Ranged)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 35)   # wiki
stats = {"attack": 100, "strength": 100, "defence": 80, "hitpoints": 150, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 60, "strbns": 60, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 45, "dslash": 45, "dcrush": 45, "dmagic": 2000, "dlight": 2000, "dstandard": 2000, "dheavy": 2000}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 161.0, "category": 'Trolls', "masters": ['vannaka', 'chaeldar', 'nieve', 'duradel']}   # wiki
xp_bonus = -100.0   # wiki
examine = "'''Normal:''' An impressive-looking troll.<br/> '''Dead:''' Not so impressive anymore!<br/> '''Decapitated:''' Even less impressive!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 284     # troll_attack
block_anim = 285      # troll_block
death_anim = 287      # troll_death
death_anim_ticks = 1
extra_anims = {'troll_ready_sword': 925, 'troll_walk_sword': 1140, 'troll_rock_throw': 1142, 'troll_treetrunk_attack': 1158, 'troll_rock_throw_lefthand': 1488}   # db — review for spec use

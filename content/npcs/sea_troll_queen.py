# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Sea Troll Queen."""
template = "melee"
npc_ids = [4315]
attack_rate = 4                # cache param_14
attack_style = 'crush, magic'        # wiki
# max_hit above is first of wiki "16 (Melee), 37 (Magic), 254 (on Wise Old Man)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 15)   # wiki
stats = {"attack": 100, "strength": 70, "defence": 100, "hitpoints": 200, "magic": 150, "ranged": 1}   # wiki
bonuses = {"attbns": 100, "strbns": 40, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 40, "dcrush": 40, "dmagic": 40, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = -97.5   # wiki
examine = 'The mother of all sea trolls!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3991    # swan_queen_attack
block_anim = 3990     # swan_queen_defend
death_anim = 3993     # swan_queen_death
death_anim_ticks = 4

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Stone Guardian."""
template = "ranged"
npc_ids = [8065]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 16                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'ranged'        # wiki
respawn = 25                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 138, "hitpoints": 62, "magic": 118, "ranged": 128}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 10, "arange": 10, "rngbns": 10, "dstab": 10, "dslash": 10, "dcrush": 0, "dmagic": 55, "dlight": 25, "dstandard": 25, "dheavy": 25}   # wiki (cache params win at runtime until file-first refactor)
examine = 'An ancient stone automaton.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7923    # ds2_stone_guardian_attack
block_anim = 7925     # ds2_stone_guardian_defend
death_anim = 7924     # ds2_stone_guardian_death
death_anim_ticks = 5
extra_anims = {'ds2_stone_guardian_melee': 7927, 'ds2_stone_guardian_attack_move': 8410}   # db — review for spec use

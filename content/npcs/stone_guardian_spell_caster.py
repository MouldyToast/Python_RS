# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Stone Guardian — spell caster."""
template = "spell_caster"
npc_ids = [8066]
spell = "fire_blast"          # inferred: wiki max_hit=16        VERIFY
max_hit = 16                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 138, "hitpoints": 62, "magic": 128, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 10, "mbns": 10, "arange": 0, "rngbns": 0, "dstab": 40, "dslash": 40, "dcrush": 35, "dmagic": 35, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'An ancient stone automaton.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7923    # ds2_stone_guardian_attack
block_anim = 7925     # ds2_stone_guardian_defend
death_anim = 7924     # ds2_stone_guardian_death
death_anim_ticks = 5
extra_anims = {'ds2_stone_guardian_melee': 7927, 'ds2_stone_guardian_attack_move': 8410}   # db — review for spec use

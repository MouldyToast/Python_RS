# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Fragment of Seren."""
template = "ranged"
npc_ids = [8917, 8918]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 7                # cache param_14
attack_style = 'slash, ranged'        # wiki
# max_hit above is first of wiki "12+12 (standard), 3+3 (Protect from Missiles), Max HP minus 1 (special)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 242, "strength": 288, "defence": 102, "hitpoints": 1000, "magic": 102, "ranged": 235}   # wiki
bonuses = {"attbns": 236, "strbns": 44, "amagic": 0, "mbns": 0, "arange": 224, "rngbns": 0, "dstab": 320, "dslash": 220, "dcrush": 320, "dmagic": 10, "dlight": 480, "dstandard": 480, "dheavy": 480}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 55.0   # wiki
examine = 'The brightest light casts the darkest shadow.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8379    # dark_lord_attack_melee
block_anim = 8372     # dark_lord_ready (idle fallback)
death_anim = 8384     # dark_lord_death
death_anim_ticks = 12
attack_sounds = ['synth_4178']
death_sounds = ['synth_4145', 'synth_4160']
extra_anims = {'dark_lord_teleport_spawn': 8374, 'dark_lord_attack_ranged': 8375, 'dark_lord_attack_ranged_single': 8376, 'dark_lord_attack_ranged_multiple': 8377, 'dark_lord_attack_healer': 8378, 'dark_lord_attack_powerblast': 8380, 'dark_lord_ranged_proj_01': 8381, 'dark_lord_ranged_proj_02': 8382, 'dark_lord_powerblast_proj': 8383}   # db — review for spec use

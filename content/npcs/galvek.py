# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Galvek — spell caster."""
template = "spell_caster"
npc_ids = [8095, 8096, 8097, 8098]
spell = "fire_wave"          # inferred: cb=608        VERIFY
attack_rate = 6                # cache param_14
attack_style = 'slash, ranged, magic, dragonfire'        # wiki
# max_hit above is first of wiki "28 (Ranged), 28 (Slash), 28 (Magic), 121 (Dragonfire)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 632, "strength": 268, "defence": 188, "hitpoints": 1200, "magic": 160, "ranged": 246}   # wiki
bonuses = {"attbns": 34, "strbns": 0, "amagic": 160, "mbns": 42, "arange": 180, "rngbns": 6, "dstab": 80, "dslash": 140, "dcrush": 140, "dmagic": 280, "dlight": 86, "dstandard": 86, "dheavy": 86}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 42.5   # wiki
examine = "This is what fear looks like.<br/>'''When dead:''' This is what death looks like."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7900    # galvek_grounded_slash
block_anim = 7902     # galvek_grounded_ready (idle fallback)
death_anim = 7915     # galvek_death
death_anim_ticks = 10
extra_anims = {'galvek_grounded_breath': 7901, 'galvek_flight_breath': 7904, 'galvek_grounded_launch_special': 7910, 'galvek_flight_launch_special': 7911, 'galvek_grounded_stomp': 7912, 'galvek_death_loop': 7916}   # db — review for spec use

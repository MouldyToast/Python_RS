# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Kruk."""
template = "ranged"
npc_ids = [6805]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 4                # cache param_14
attack_style = 'slash, ranged'        # wiki
# max_hit above is first of wiki "33 (melee), 37 (ranged)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 130, "strength": 130, "defence": 150, "hitpoints": 210, "magic": 130, "ranged": 170}   # wiki
bonuses = {"attbns": 160, "strbns": 90, "amagic": 0, "mbns": 0, "arange": 150, "rngbns": 70, "dstab": 100, "dslash": 100, "dcrush": 100, "dmagic": 250, "dlight": 100, "dstandard": 100, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 25.0   # wiki
examine = 'A large ninja monkey wielding two scimitars.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1394    # m_monkey_attack_bow
block_anim = 1393     # m_monkey_block_scimitar
death_anim = 1384     # m_monkey_death
death_anim_ticks = 3
extra_anims = {'m_monkey_attack_scimitar': 1392, 'm_monkey_block_bow': 1395, 'm_monkey_attack_doublescimitar': 1396, 'm_monkey_block_doublescimitar': 1397}   # db — review for spec use

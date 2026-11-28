# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Monkey Archer."""
template = "ranged"
npc_ids = [5272, 5273, 5274]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 20                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 80, "strength": 80, "defence": 80, "hitpoints": 50, "magic": 1, "ranged": 110}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 50.0, "category": 'Monkeys', "masters": ['turael', 'spria']}   # wiki
examine = 'A bow wielding ninja monkey.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1394    # m_monkey_attack_bow
block_anim = 1393     # m_monkey_block_scimitar
death_anim = 1384     # m_monkey_death
death_anim_ticks = 3
extra_anims = {'m_monkey_attack_scimitar': 1392, 'm_monkey_block_bow': 1395, 'm_monkey_attack_doublescimitar': 1396, 'm_monkey_block_doublescimitar': 1397}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.mm_small_ninja_monkey_bones"},   # cache param_46 (= wiki)
    ],
    "tertiary": [
        {"obj": "obj.arceuus_corpse_monkey", "num": 1, "den": 35},   # wiki
    ],
}

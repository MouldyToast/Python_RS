# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Oipuis."""
template = "melee"
npc_ids = [5259]
max_hit = 14                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 130, "strength": 130, "defence": 130, "hitpoints": 130, "magic": 130, "ranged": 1}   # wiki
bonuses = {"attbns": 50, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 130.0, "category": 'Monkeys', "masters": ['Turael', 'Spria']}   # wiki
examine = 'A large ninja monkey wielding two scimitars.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1394    # m_monkey_attack_bow
block_anim = 1393     # m_monkey_block_scimitar
death_anim = 1384     # m_monkey_death
death_anim_ticks = 3
extra_anims = {'m_monkey_attack_scimitar': 1392, 'm_monkey_block_bow': 1395, 'm_monkey_attack_doublescimitar': 1396, 'm_monkey_block_doublescimitar': 1397}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.mm_medium_ninja_monkey_bones"},   # cache param_46 (= wiki)
    ],
}

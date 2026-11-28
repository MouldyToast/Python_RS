# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Monkey Zombie."""
template = "melee"
npc_ids = [5283]
max_hit = 7                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 100, "strength": 60, "defence": 60, "hitpoints": 60, "magic": 60, "ranged": 1}   # wiki
bonuses = {"attbns": 15, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 60.0, "category": 'Monkeys, Zombies', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'A recently deceased monkey. Its flesh seems to be worse for the wear.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1394    # m_monkey_attack_bow
block_anim = 1393     # m_monkey_block_scimitar
death_anim = 1384     # m_monkey_death
death_anim_ticks = 3
extra_anims = {'m_monkey_attack_scimitar': 1392, 'm_monkey_block_bow': 1395, 'm_monkey_attack_doublescimitar': 1396, 'm_monkey_block_doublescimitar': 1397}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Monkey paw' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.mm_small_zombie_monkey_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.mm_large_zombie_monkey_bones"},   # wiki  VERIFY: cache param_46=mm_small_zombie_monkey_bones
    ],
    "tertiary": [
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
    ],
}

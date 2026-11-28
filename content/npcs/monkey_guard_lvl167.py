# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Monkey Guard."""
template = "melee"
npc_ids = [5275, 5276]
max_hit = 14                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 130, "strength": 130, "defence": 200, "hitpoints": 130, "magic": 130, "ranged": 1}   # wiki
bonuses = {"attbns": 50, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 133.0, "category": 'Monkeys', "masters": ['turael', 'spria']}   # wiki
xp_bonus = 2.5   # wiki
examine = 'A huge brutish gorilla armoured with dangerous looking vambraces.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1402    # m_gorilla_attack
block_anim = 1403     # m_gorilla_block
death_anim = 1404     # m_gorilla_death
death_anim_ticks = 3
extra_anims = {'m_gorilla_guard_attack': 1406}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.mm_normal_gorilla_monkey_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.mm_bearded_gorilla_monkey_bones"},   # wiki  VERIFY: cache param_46=mm_normal_gorilla_monkey_bones
    ],
    "tertiary": [
        {"obj": "obj.arceuus_corpse_monkey", "num": 1, "den": 35},   # wiki
    ],
}

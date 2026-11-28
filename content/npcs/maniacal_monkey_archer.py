# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Maniacal Monkey Archer."""
template = "ranged"
npc_ids = [7119]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 24                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 120, "strength": 80, "defence": 80, "hitpoints": 60, "magic": 1, "ranged": 200}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Monkeys', "masters": ['turael', 'spria']}   # wiki
examine = 'It looks like someone has tampered with its mind.'   # wiki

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
    "main": {
        "total": 20,
        "entries": [
            {"obj": "obj.steel_scimitar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.maple_shortbow", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.plank_oak", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.unidentified_guam", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.banana", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_arrow_p++", "weight": 1, "count": 5},   # wiki
            {"obj": "obj.2doseantipoison", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.bass", "weight": 4, "count": 2},   # wiki
            {"obj": "obj.1doseprayerrestore", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rope", "weight": 1, "count": 1},   # wiki
        ],
    },
}

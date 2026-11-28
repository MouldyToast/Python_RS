# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Corrupted Unicorn."""
template = "melee"
npc_ids = [9043]
max_hit = 17                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 75, "strength": 72, "defence": 24, "hitpoints": 44, "magic": 24, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A crystal formed horse with a crystal formed horn.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6376    # unicorn_rework_attack
block_anim = 6375     # unicorn_rework_defend
death_anim = 6377     # unicorn_rework_death
death_anim_ticks = 3
extra_anims = {'unicorn_rework_pitfall_death': 10928, 'unicorn_rework_leap_proj1': 10930, 'unicorn_rework_leap_proj2': 10931}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.gauntlet_crystal_shard_hm", "count": "50..100"},   # wiki
    ],
    "main": {
        "total": 21,
        "entries": [
            {"obj": "obj.gauntlet_crystal_shard_hm", "weight": 9, "count": "7..14"},   # wiki
            {"nothing": True, "weight": 6},   # wiki
            {"obj": "obj.gauntlet_raw_food", "weight": 3, "count": "2..4"},   # wiki
            # {"weight": 2, "count": 1},  # VERIFY unresolved: wiki name 'Grym leaf (corrupted)'
            {"obj": "obj.gauntlet_teleport_crystal_hm", "weight": 1, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        # {"num": 2, "den": 7},  # VERIFY unresolved: wiki name 'Weapon frame (corrupted)'
    ],
}

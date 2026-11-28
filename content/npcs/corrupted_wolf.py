# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Corrupted Wolf."""
template = "melee"
npc_ids = [9045]
max_hit = 19                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 159, "strength": 99, "defence": 22, "hitpoints": 52, "magic": 22, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "A little too scary to be man's best friend."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6559    # dog_update_wolf_attack
block_anim = 6557     # dog_update_wolf_defend
death_anim = 6558     # dog_update_wolf_death
death_anim_ticks = 5
extra_anims = {'dog_update_wolf_death_quick': 8335}   # db — review for spec use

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

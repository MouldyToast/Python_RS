# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Corrupted Rat."""
template = "melee"
npc_ids = [9040]
max_hit = 14                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 42, "strength": 48, "defence": 6, "hitpoints": 14, "magic": 6, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'I wonder if he knows any corrupted turtles?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4933    # giant_rat_update_attack
block_anim = 4934     # giant_rat_update_defend
death_anim = 4935     # giant_rat_update_death
death_anim_ticks = 5
extra_anims = {'giant_rat_update_death_fast': 8334}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.gauntlet_crystal_shard_hm", "count": "10..30"},   # wiki
    ],
    "main": {
        "total": 24,
        "entries": [
            {"nothing": True, "weight": 9},   # wiki
            {"obj": "obj.gauntlet_crystal_shard_hm", "weight": 9, "count": "3..7"},   # wiki
            {"obj": "obj.gauntlet_raw_food", "weight": 3, "count": "1..3"},   # wiki
            # {"weight": 2, "count": 1},  # VERIFY unresolved: wiki name 'Grym leaf (corrupted)'
            {"obj": "obj.gauntlet_teleport_crystal_hm", "weight": 1, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        # {"num": 1, "den": 4},  # VERIFY unresolved: wiki name 'Weapon frame (corrupted)'
    ],
}

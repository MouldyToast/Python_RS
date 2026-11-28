# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Tortoise."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [6075]
max_hit = 10                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 20)   # wiki
stats = {"attack": 15, "strength": 90, "defence": 80, "hitpoints": 100, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A large tortoise.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3960    # battle_tortoise_attack
block_anim = 3961     # battle_tortoise_defend
death_anim = 3962     # battle_tortoise_death
death_anim_ticks = 3
extra_anims = {'battle_tortoise_archer_attack': 3954, 'battle_tortoise_mage_attack': 3955, 'battle_tortoise_archer_mage_attack': 3956, 'battle_tortoise_archer_mage_tortoise_attack': 3957, 'battle_tortoise_archer_tortoise_attack': 3958, 'battle_tortoise_mage_tortoise_attack': 3959}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 148 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 148,
        "entries": [
            {"obj": "obj.naturerune", "weight": 10, "count": "1..3"},   # wiki
            {"obj": "obj.steel_arrow", "weight": 20, "count": "12..23"},   # wiki
            {"obj": "obj.earthrune", "weight": 5, "count": "10..14"},   # wiki
            {"obj": "obj.cabbage_seed", "weight": 10, "count": "10..19"},   # wiki
            {"obj": "obj.cert_cabbage", "weight": 20, "count": "20..59", "noted": True},   # wiki
            {"obj": "obj.pineapple", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.worm_batta", "weight": 8, "count": 1},   # wiki
            # {"weight": 20, "count": 1},  # VERIFY unresolved: wiki name 'Swamp toad (item)'
            {"nothing": True, "weight": 10},   # wiki
            {"obj": "obj.battle_tortoise_shell", "weight": 10, "count": "1..3"},   # wiki
            {"obj": "obj.mahogany_logs", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.teak_logs", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.teak_logs", "weight": 1, "count": 2},   # wiki
            {"shared": "herb", "weight": 10},   # wiki
            {"shared": "seed", "weight": 10},   # wiki
        ],
    },
}

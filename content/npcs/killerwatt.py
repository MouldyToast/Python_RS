# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Killerwatt."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [469, 470]
attack_rate = 2                # cache param_14
attack_style = 'crush, magical ranged'        # wiki
# max_hit above is first of wiki "8 (Ranged), 6 (Melee), 15 (Ranged; without Insulated boots)" (multi-style)   VERIFY
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 60)   # wiki
stats = {"attack": 50, "strength": 50, "defence": 40, "hitpoints": 51, "magic": 67, "ranged": 67}   # wiki
bonuses = {"attbns": 30, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 10, "dcrush": 10, "dmagic": 20, "dlight": -10, "dstandard": -10, "dheavy": -10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 51.0, "category": 'Killerwatts', "masters": ['mazchna']}   # wiki
examine = 'An angry electrical shock!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3163    # killerwatt_biped_attack
block_anim = 3165     # killerwatt_biped_block
death_anim = 3162     # killerwatt_biped_death
death_anim_ticks = 1
extra_anims = {'killerwatt_biped_spawn': 10725}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 158 > modal denominator 140; total widened
drops = {
    "always": [
        {"obj": "obj.ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 158,
        "entries": [
            {"obj": "obj.staff_of_fire", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.staff_of_air", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.fire_battlestaff", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.air_battlestaff", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 3, "count": 5},   # wiki
            {"obj": "obj.airrune", "weight": 2, "count": 17},   # wiki
            {"obj": "obj.firerune", "weight": 5, "count": 18},   # wiki
            {"obj": "obj.firerune", "weight": 8, "count": 45},   # wiki
            {"obj": "obj.naturerune", "weight": 11, "count": 8},   # wiki
            {"obj": "obj.naturerune", "weight": 1, "count": 37},   # wiki
            {"obj": "obj.chaosrune", "weight": 9, "count": 4},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.steamrune", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.mcannonball", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.coins", "weight": 23, "count": 11},   # wiki
            {"obj": "obj.coins", "weight": 28, "count": 44},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 76},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 127},   # wiki
            {"obj": "obj.coins", "weight": 11, "count": 200},   # wiki
            {"obj": "obj.fire_orb", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.soda_ash", "weight": 1, "count": 4},   # wiki
            {"shared": "herb", "weight": 35},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.mystic_fire_staff", "num": 1, "den": 512},   # wiki
        ],
    },
}

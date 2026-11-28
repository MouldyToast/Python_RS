# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Skeleton."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [70, 71, 72, 73, 3565, 3972, 3973, 3974, 7265]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 70                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 15, "strength": 18, "defence": 17, "hitpoints": 29, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 5, "dslash": 5, "dcrush": -5, "dmagic": 0, "dlight": 5, "dstandard": 5, "dheavy": 5}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 29.0, "category": 'Skeletons', "masters": ['turael', 'spria', 'krystilia', 'mazchna']}   # wiki
examine = 'Could do with gaining a few pounds.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5487    # skeleton_update_attack_sword
block_anim = 5489     # skeleton_update_defend
death_anim = 5491     # skeleton_update_death
death_anim_ticks = 6
extra_anims = {'skeleton_update_attack_weapon': 5485, 'skeleton_update_attack_weapon_transparent': 5486, 'skeleton_update_attack_sword_transparent': 5488, 'skeleton_update_defend_transparent': 5490, 'skeleton_update_death_transparent': 5492, 'skeleton_update_giant_attack': 5499, 'skeleton_update_giant_attack_transparent': 5500, 'skeleton_update_giant_defend': 5501, 'skeleton_update_giant_defend_transparent': 5502, 'skeleton_update_giant_death': 5503, 'skeleton_update_giant_death_transparent': 5504, 'skeleton_update_giant_vary3_attack': 5507, 'skeleton_update_giant_vary3_defend': 5508, 'skeleton_update_giant_vary3_death': 5509, 'skeleton_update_champion_attack': 5512, 'skeleton_update_champion_defend': 5513, 'skeleton_update_champion_death': 5514, 'skeleton_update_champ_spotanim': 5515, 'skeleton_update_gorilla_attack': 5519, 'skeleton_update_gorilla_defend': 5520, 'skeleton_update_gorilla_death': 5521, 'skeleton_update_thrall_spawn': 9048, 'skeleton_update_champion_attack_thrall': 13672, 'skeleton_update_champion_defend_thrall': 13673, 'skeleton_update_champion_death_thrall': 13674, 'skeleton_update_thrall_spawn_raised': 13684}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.bronze_arrow", "weight": 7, "count": 2},   # wiki
            {"obj": "obj.bronze_arrow", "weight": 4, "count": 5},   # wiki
            {"obj": "obj.iron_arrow", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 2, "count": 15},   # wiki
            {"obj": "obj.earthrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.firerune", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.chaosrune", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.naturerune", "weight": 1, "count": 3},   # wiki
            {"obj": "obj.steel_arrow", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 18, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 15, "count": 12},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 16},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 25},   # wiki
            {"obj": "obj.coins", "weight": 4, "count": 33},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 48},   # wiki
            {"nothing": True, "weight": 18},   # wiki
            {"obj": "obj.iron_dagger", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.fire_talisman", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_ore", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.grain", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 21},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 14, "condition": "wilderness"},   # wiki
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 100, "clue": "beginner"},   # wiki
        {"obj": "obj.champions_challenge_skeleton", "num": 1, "den": 5000},   # wiki
    ],
}

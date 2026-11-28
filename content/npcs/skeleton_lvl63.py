# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Skeleton."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [6447]
max_hit = 7                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 56, "strength": 61, "defence": 45, "hitpoints": 58, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 40, "dcrush": 0, "dmagic": 0, "dlight": 40, "dstandard": 40, "dheavy": 40}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 58.0, "category": 'Skeletons', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = "He obviously hasn't realised he's dead."   # wiki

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
            {"obj": "obj.iron_med_helm", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.bronze_axe", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.bronze_mace", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.iron_spear", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.leather_armour", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.iron_axe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.iron_dagger", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.iron_dart_p", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.leather_vambraces", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.bronze_platebody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_mace", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_warhammer", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_platebody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mithril_scimitar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.black_longsword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_platelegs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.airrune", "weight": 5, "count": 9},   # wiki
            {"obj": "obj.lawrune", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_iron", "weight": 3, "count": 7},   # wiki
            {"obj": "obj.mithril_arrow", "weight": 3, "count": 7},   # wiki
            {"obj": "obj.adamant_arrow", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.iron_arrow", "weight": 2, "count": 14},   # wiki
            {"obj": "obj.2dose1agility", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.3doseantipoison", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.3dose1attack", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.weapon_poison", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 61},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 112},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 6},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 98},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 184},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 126},   # wiki
            {"obj": "obj.arrow_shaft", "weight": 5, "count": 12},   # wiki
            {"obj": "obj.amulet_mould", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.necklace_of_minigames_2", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.unstrung_yew_longbow", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.silver_bar", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.gold_ore", "weight": 2, "count": 1},   # wiki
            {"shared": "herb", "weight": 1},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 128, "clue": "medium"},   # wiki
        {"obj": "obj.champions_challenge_skeleton", "num": 1, "den": 5000},   # wiki
    ],
}

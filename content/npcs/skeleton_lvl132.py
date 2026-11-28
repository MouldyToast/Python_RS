# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Skeleton."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [8070, 13476, 13477, 13478, 13479]
max_hit = 19                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'slash'        # wiki
respawn = 25                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 160, "strength": 180, "defence": 62, "hitpoints": 54, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 30, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 25, "dslash": 20, "dcrush": 25, "dmagic": 10, "dlight": 30, "dstandard": 30, "dheavy": 30}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 54.0, "category": 'Skeletons', "masters": ['turael', 'spria', 'mazchna']}   # wiki
xp_bonus = 2.5   # wiki
examine = "It's got a bone to pick with you."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5487    # skeleton_update_attack_sword
block_anim = 5489     # skeleton_update_defend
death_anim = 5491     # skeleton_update_death
death_anim_ticks = 6
extra_anims = {'skeleton_update_attack_weapon': 5485, 'skeleton_update_attack_weapon_transparent': 5486, 'skeleton_update_attack_sword_transparent': 5488, 'skeleton_update_defend_transparent': 5490, 'skeleton_update_death_transparent': 5492, 'skeleton_update_giant_attack': 5499, 'skeleton_update_giant_attack_transparent': 5500, 'skeleton_update_giant_defend': 5501, 'skeleton_update_giant_defend_transparent': 5502, 'skeleton_update_giant_death': 5503, 'skeleton_update_giant_death_transparent': 5504, 'skeleton_update_giant_vary3_attack': 5507, 'skeleton_update_giant_vary3_defend': 5508, 'skeleton_update_giant_vary3_death': 5509, 'skeleton_update_champion_attack': 5512, 'skeleton_update_champion_defend': 5513, 'skeleton_update_champion_death': 5514, 'skeleton_update_champ_spotanim': 5515, 'skeleton_update_gorilla_attack': 5519, 'skeleton_update_gorilla_defend': 5520, 'skeleton_update_gorilla_death': 5521, 'skeleton_update_thrall_spawn': 9048, 'skeleton_update_champion_attack_thrall': 13672, 'skeleton_update_champion_defend_thrall': 13673, 'skeleton_update_champion_death_thrall': 13674, 'skeleton_update_thrall_spawn_raised': 13684}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 120,
        "entries": [
            {"obj": "obj.adamant_axe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_sword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_scimitar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.waterrune", "weight": 4, "count": 20},   # wiki
            {"obj": "obj.cosmicrune", "weight": 6, "count": 12},   # wiki
            {"obj": "obj.chaosrune", "weight": 4, "count": 10},   # wiki
            {"obj": "obj.lawrune", "weight": 4, "count": "8..45"},   # wiki
            {"obj": "obj.mithril_arrow", "weight": 4, "count": 15},   # wiki
            {"obj": "obj.bloodrune", "weight": 2, "count": 10},   # wiki
            {"obj": "obj.mithril_bar", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 5},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 25},   # wiki
            {"obj": "obj.coins", "weight": 19, "count": 40},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 80},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 45},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": "100..200"},   # wiki
            {"shared": "herb", "weight": 1},   # wiki
            {"shared": "herb", "weight": 2},   # wiki
            {"shared": "seed", "weight": 1},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.opal_bolttips", "num": 9, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_jade", "num": 3, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_redtopaz", "num": 3, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.pearl_bolttips", "num": 9, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_sapphire", "num": 3, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_emerald", "num": 5, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_ruby", "num": 6, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_diamond", "num": 9, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_dragonstone", "num": 6, "den": 6720, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "num": 3, "den": 6720, "count": "4..10"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 100, "clue": "hard"},   # wiki
        {"obj": "obj.champions_challenge_skeleton", "num": 1, "den": 5000},   # wiki
    ],
}

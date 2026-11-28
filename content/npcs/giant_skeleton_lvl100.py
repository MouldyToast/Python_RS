# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Giant skeleton."""
template = "melee"
npc_ids = [6440]
max_hit = 11                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 84, "strength": 80, "defence": 80, "hitpoints": 110, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 15, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 40, "dcrush": 0, "dmagic": 0, "dlight": 40, "dstandard": 40, "dheavy": 40}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 110.0, "category": 'Skeletons', "masters": ['turael', 'spria', 'mazchna', 'vannaka']}   # wiki
examine = "A giant skeleton or a giant's skeleton?"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5499    # skeleton_update_giant_attack
block_anim = 5501     # skeleton_update_giant_defend
death_anim = 5503     # skeleton_update_giant_death
death_anim_ticks = 6
extra_anims = {'skeleton_update_giant_attack_transparent': 5500, 'skeleton_update_giant_defend_transparent': 5502, 'skeleton_update_giant_death_transparent': 5504, 'skeleton_update_giant_vary3_attack': 5507, 'skeleton_update_giant_vary3_defend': 5508, 'skeleton_update_giant_vary3_death': 5509}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.iron_kiteshield", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.bronze_full_helm", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.bronze_plateskirt", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.iron_warhammer", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.steel_dagger", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.steel_spear", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.shortbow", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.iron_battleaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.iron_scimitar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_axe", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.steel_chainbody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mithril_mace", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.magic_staff", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.black_longsword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.steel_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.steel_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_sq_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_battleaxe", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_scimitar", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.bloodrune", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.steel_arrow", "weight": 2, "count": 11},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_steel_poisoned+", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.steel_javelin_p+", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_silver", "weight": 3, "count": 5},   # wiki
            {"obj": "obj.adamant_arrow", "weight": 2, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 17},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 41},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 142},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 206},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 106},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 323},   # wiki
            {"obj": "obj.studs", "weight": 5, "count": 6},   # wiki
            {"obj": "obj.nails", "weight": 5, "count": 12},   # wiki
            {"obj": "obj.unlit_candle", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.3dose1strength", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.knife", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.gold_ore", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamantite_bar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.sapphire_ring", "weight": 2, "count": 1},   # wiki
            {"shared": "herb", "weight": 5},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 128, "clue": "medium"},   # wiki
        {"obj": "obj.champions_challenge_skeleton", "num": 1, "den": 5000},   # wiki
    ],
}

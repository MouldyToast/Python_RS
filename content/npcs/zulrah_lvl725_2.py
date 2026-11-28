# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zulrah — BOSS. TODO: port from OpenRune (content/bosses/... sitting 6)."""
template = "boss"
npc_ids = [2042, 2044]
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 300, "hitpoints": 500, "magic": 300, "ranged": 300}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 50, "mbns": 20, "arange": 50, "rngbns": 20, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": -45, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 500.0, "category": 'Bosses', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
examine = 'The green hooded serpent of the poison waste.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5806    # snakeboss_attack_tail_left
block_anim = 5808     # snakeboss_defend
death_anim = 5804     # snakeboss_death
death_anim_ticks = 5
extra_anims = {'snakeboss_pet_attack': 1741, 'snakeboss_pet_defend': 1742, 'snakeboss_pet_death': 2408, 'snakeboss_pet_spawn': 2413, 'snakeboss_blowpipe_attack': 5061, 'snakeboss_attack_acidx3': 5068, 'snakeboss_attack_acidx1': 5069, 'snakeboss_spawn': 5071, 'snakeboss_attack_tail_right': 5807, 'snakeboss_blowpipe_attack_ornament': 10656}   # db — review for spec use

# drops VERIFY (scraper): main weight rounded: 'Raw shark' 4.5/249 -> 4
# drops VERIFY (scraper): main weight rounded: 'Shark lure' 4.5/249 -> 4
drops = {
    "always": [
        {"obj": "obj.snakeboss_scale", "count": "100..299"},   # wiki
    ],
    "main": {
        "total": 249,
        "entries": [
            {"obj": "obj.cert_flax", "weight": 10, "count": 1000, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_battlestaff", "weight": 10, "count": 10, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.dragon_med_helm", "weight": 2, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.dragon_halberd", "weight": 2, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.deathrune", "weight": 12, "count": 250, "rolls": 2},   # wiki
            {"obj": "obj.lawrune", "weight": 12, "count": 200, "rolls": 2},   # wiki
            {"obj": "obj.chaosrune", "weight": 12, "count": 400, "rolls": 2},   # wiki
            {"obj": "obj.cert_snapdragon", "weight": 2, "count": 10, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_dwarf_weed", "weight": 2, "count": 30, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_toadflax", "weight": 2, "count": 25, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_torstol", "weight": 2, "count": 10, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.palm_tree_seed", "weight": 6, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.papaya_tree_seed", "weight": 6, "count": 3, "rolls": 2},   # wiki
            {"obj": "obj.calquat_tree_seed", "weight": 6, "count": 2, "rolls": 2},   # wiki
            {"obj": "obj.magic_tree_seed", "weight": 4, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.toadflax_seed", "weight": 2, "count": 2, "rolls": 2},   # wiki
            {"obj": "obj.snapdragon_seed", "weight": 2, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.dwarf_weed_seed", "weight": 2, "count": 2, "rolls": 2},   # wiki
            {"obj": "obj.torstol_seed", "weight": 2, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.spirit_tree_seed", "weight": 1, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.cert_village_snake_skin", "weight": 11, "count": 35, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 11, "count": 2, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 10, "count": 1500, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_yew_logs", "weight": 10, "count": 35, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 8, "count": 20, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_coal", "weight": 8, "count": 200, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_dragon_bones", "weight": 8, "count": 12, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_mahogany_logs", "weight": 8, "count": 50, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_raw_shark", "weight": 4, "count": 35, "noted": True},   # wiki
            {"obj": "obj.shark_lure", "weight": 4, "count": 70},   # wiki
            {"obj": "obj.cert_mantaray", "weight": 3, "count": 35, "noted": True},   # wiki
            {"obj": "obj.teleportscroll_zulandra", "weight": 15, "count": 4, "rolls": 2},   # wiki
            {"obj": "obj.cert_antidote++4", "weight": 9, "count": 10, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.xbows_bolt_tips_dragonstone", "weight": 8, "count": 12, "rolls": 2},   # wiki
            {"obj": "obj.cert_grapes", "weight": 6, "count": 250, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_coconut", "weight": 6, "count": 20, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.swamp_tar", "weight": 5, "count": 1000, "rolls": 2},   # wiki
            {"obj": "obj.snakeboss_scale", "weight": 5, "count": 500, "rolls": 2},   # wiki
            {"shared": "rareDrop", "weight": 10},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.blowpipe_fang", "num": 1, "den": 1024, "rolls": 2},   # wiki
            {"obj": "obj.magic_fang", "num": 1, "den": 1024, "rolls": 2},   # wiki
            {"obj": "obj.serpentine_visage", "num": 1, "den": 1024, "rolls": 2},   # wiki
            {"obj": "obj.uncut_onyx", "num": 1, "den": 1024, "rolls": 2},   # wiki
            {"obj": "obj.cyan_mutagen", "num": 1, "den": 13107, "rolls": 2},   # wiki
            {"obj": "obj.red_mutagen", "num": 1, "den": 13107, "rolls": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 75, "clue": "elite"},   # wiki
        {"obj": "obj.jar_of_swamp", "num": 1, "den": 3000},   # wiki
        {"obj": "obj.snakepet", "num": 1, "den": 4000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

# Uncomment when hand-writing the spec (api/bosses lands at sitting 3):
# from api.bosses.dsl.boss_dsl import boss, ability, phase, weighted
# from api.bosses.spec.effect import Anim, Hit, Projectile
# from api.bosses.spec.condition import WithinMeleeRange
# from api.bosses.spec.damage_expr import Roll
#
# spec = boss(...)
spec = None  # boss stub — routes legacy until hand-written (startup INFO)

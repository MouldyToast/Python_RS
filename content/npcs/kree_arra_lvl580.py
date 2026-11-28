# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Kree'arra."""
template = "ranged"
npc_ids = [3162]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 3                # cache param_14
attack_style = 'ranged, ranged magic, magical melee'        # wiki
# max_hit above is first of wiki "69 (Ranged), 21 (Magic), 25 (Melee)" (multi-style)   VERIFY
respawn = 150                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 300, "strength": 200, "defence": 260, "hitpoints": 255, "magic": 200, "ranged": 380}   # wiki
bonuses = {"attbns": 136, "strbns": 12, "amagic": 0, "mbns": 0, "arange": 120, "rngbns": 50, "dstab": 180, "dslash": 180, "dcrush": 180, "dmagic": 200, "dlight": 200, "dstandard": 200, "dheavy": 200}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 357.0, "category": 'Aviansie, Bosses', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 40.0   # wiki
examine = 'Graceful avatar of Armadyl.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6980    # godwars_armadyl_avatar_wind_attack
block_anim = 6978     # godwars_armadyl_avatar_defend
death_anim = 6979     # godwars_armadyl_avatar_death
death_anim_ticks = 5
attack_sounds = ['synth_3882']
extra_anims = {'godwars_armadyl_avatar_claw_attack': 6981}   # db — review for spec use

# drops VERIFY (scraper): main weight rounded: 'Coins' 43.7/127 -> 44
# drops VERIFY (scraper): main weight rounded: 'Coins' 1.25/127 -> 1
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.feather", "count": "1..16"},   # wiki  VERIFY: cache param_46=big_bones
        {"obj": "obj.nex_frozen_key_armadyl"},   # wiki  VERIFY: cache param_46=big_bones
    ],
    "main": {
        "total": 127,
        "entries": [
            {"obj": "obj.black_dragonhide_body", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.xbows_crossbow_runite", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.mindrune", "weight": 8, "count": "586..601"},   # wiki
            {"obj": "obj.rune_arrow", "weight": 8, "count": "100..105"},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite", "weight": 8, "count": "20..25"},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite_tipped_dragonstone_enchanted", "weight": 8, "count": "5..10"},   # wiki
            {"obj": "obj.coins", "weight": 44, "count": "19500..20000"},   # wiki
            {"obj": "obj.3doserangerspotion", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.3dose2defense", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.cert_unidentified_dwarf_weed", "weight": 8, "count": "8..13", "noted": True},   # wiki
            {"obj": "obj.dwarf_weed_seed", "weight": 8, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": "20500..21000"},   # wiki
            {"obj": "obj.crystal_key", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.yew_seed", "weight": 1, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.armadyl_helmet", "num": 1, "den": 381},   # wiki
            {"obj": "obj.armadyl_chestplate", "num": 1, "den": 381},   # wiki
            {"obj": "obj.armadyl_skirt", "num": 1, "den": 381},   # wiki
            {"obj": "obj.godwars_godsword_hilt_armadyl", "num": 1, "den": 508},   # wiki
            {"obj": "obj.godwars_godsword_blade1", "num": 1, "den": 762},   # wiki
            {"obj": "obj.godwars_godsword_blade2", "num": 1, "den": 762},   # wiki
            {"obj": "obj.godwars_godsword_blade3", "num": 1, "den": 762},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 250, "clue": "elite"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.armadylpet", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

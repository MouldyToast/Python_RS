# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Insatiable Bloodveld."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7397]
max_hit = 15                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 190, "strength": 145, "defence": 85, "hitpoints": 290, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 2900.0, "category": 'Bloodveld', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "I wouldn't want to get near that tongue."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1552    # bloodveld_attack
block_anim = 1550     # bloodveld_defend
death_anim = 1553     # bloodveld_death
death_anim_ticks = 1
extra_anims = {'bloodveld_attack_move': 8651}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 138 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.vile_ashes"},   # cache param_46 (= wiki)
        {"obj": "obj.arceuus_corpse_bloodveld"},   # wiki  VERIFY: cache param_46=vile_ashes
    ],
    "main": {
        "total": 138,
        "entries": [
            {"obj": "obj.steel_axe", "weight": 4, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.steel_full_helm", "weight": 4, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.steel_scimitar", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.black_armoured_boots", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.mithril_sq_shield", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.mithril_chainbody", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.firerune", "weight": 8, "count": 60, "rolls": 3},   # wiki
            {"obj": "obj.bloodrune", "weight": 3, "count": 3, "rolls": 3},   # wiki
            {"obj": "obj.bloodrune", "weight": 5, "count": 10, "rolls": 3},   # wiki
            {"obj": "obj.bloodrune", "weight": 1, "count": 30, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 10, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 40, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 30, "count": 120, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 200, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 450, "rolls": 3},   # wiki
            {"obj": "obj.bones", "weight": 10, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.big_bones", "weight": 7, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.big_bones", "weight": 3, "count": 3, "rolls": 3},   # wiki
            {"obj": "obj.gold_ore", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.meat_pizza", "weight": 3, "count": 1, "rolls": 3},   # wiki
            {"shared": "herb", "weight": 1},   # wiki
            {"shared": "gem", "weight": 4},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 10, "den": 256, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

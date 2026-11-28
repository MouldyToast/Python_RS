# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodveld."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [484, 485, 486, 487]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
respawn = 21                   # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 75, "strength": 45, "defence": 30, "hitpoints": 120, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 120.0, "category": 'Bloodveld', "masters": ['krystilia', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'The tongue of evil.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1552    # bloodveld_attack
block_anim = 1550     # bloodveld_defend
death_anim = 1553     # bloodveld_death
death_anim_ticks = 1
extra_anims = {'bloodveld_attack_move': 8651}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Reward casket (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): shared gem denominator 32 != main total 128
# drops VERIFY (scraper): main weights sum 135 > modal denominator 128; total widened
drops = {
    "always": [
        {"obj": "obj.vile_ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 135,
        "entries": [
            {"obj": "obj.steel_axe", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.steel_full_helm", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.steel_scimitar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.black_armoured_boots", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_sq_shield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mithril_chainbody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.firerune", "weight": 8, "count": 60},   # wiki
            {"obj": "obj.bloodrune", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.bloodrune", "weight": 5, "count": 10},   # wiki
            {"obj": "obj.bloodrune", "weight": 1, "count": 30},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 40},   # wiki
            {"obj": "obj.coins", "weight": 30, "count": 120},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 200},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 450},   # wiki
            {"obj": "obj.bones", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.big_bones", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.big_bones", "weight": 3, "count": 3},   # wiki
            {"obj": "obj.gold_ore", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.meat_pizza", "weight": 3, "count": 1},   # wiki
            {"shared": "herb", "weight": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki  VERIFY: access den 32 != total
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.arceuus_corpse_bloodveld", "num": 1, "den": 35},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 256, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

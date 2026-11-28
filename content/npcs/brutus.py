# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Brutus."""
template = "melee"
npc_ids = [15626, 15627]
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
# max_hit above is first of wiki "3 (melee), 19 (special)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 25)   # wiki
stats = {"attack": 12, "strength": 25, "defence": 10, "hitpoints": 58, "magic": 8, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -7, "dslash": -7, "dcrush": -7, "dmagic": -3, "dlight": -7, "dstandard": -7, "dheavy": -7}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 116.0, "category": 'Cows', "masters": ['turael', 'spria']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
xp_bonus = 100.0   # wiki
examine = "Doesn't skip leg day."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13783   # cow_boss_attack
block_anim = 13787    # cow_boss_defend
death_anim = 13784    # cow_boss_death
death_anim_ticks = 4
attack_sounds = ['synth_11204', 'synth_11207', 'synth_11206', 'synth_11205', 'synth_11203', 'synth_11208']
death_sounds = ['synth_11246', 'synth_11245']
extra_anims = {'cow_boss_charge': 13778, 'cow_boss_ghost_charge': 13779, 'cow_boss_heavy_breath': 13780, 'cow_boss_stomp': 13785, 'cow_boss_ghost_stomp': 13786, 'cow_boss_spawn': 13790, 'cow_boss_spirit_stomp': 13791, 'cow_boss_ghost_spirit_stomp': 13792, 'cow_boss_charge_start_fade_out': 13795, 'cow_boss_ghost_charge_start_fade_out': 13796, 'cow_boss_charge_end_fade_in': 13797, 'cow_boss_ghost_charge_end_fade_in': 13798, 'cow_boss_stomp_fade_in': 13799, 'cow_boss_ghost_stomp_fade_in': 13800}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 106 > modal denominator 81; total widened
drops = {
    "always": [
        {"obj": "obj.bull_bones"},   # wiki
        {"obj": "obj.raw_tbone_steak"},   # wiki
    ],
    "pre_roll": [
        {"obj": "obj.mooleta", "num": 5, "den": 150},   # wiki
        {"obj": "obj.bottomless_milk_bucket", "num": 4, "den": 150},   # wiki
        {"obj": "obj.cow_slippers", "num": 1, "den": 150},   # wiki
    ],
    "main": {
        "total": 106,
        "entries": [
            {"obj": "obj.iron_full_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_platebody", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_platelegs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.iron_plateskirt", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.iron_arrow", "weight": 10, "count": 14},   # wiki
            {"obj": "obj.airrune", "weight": 10, "count": 29},   # wiki
            {"obj": "obj.mindrune", "weight": 8, "count": 18},   # wiki
            {"obj": "obj.chaosrune", "weight": 2, "count": 12},   # wiki
            {"obj": "obj.potato_seed", "weight": 10, "count": 3},   # wiki
            {"obj": "obj.acorn", "weight": 5, "count": 2},   # wiki
            {"obj": "obj.cert_raw_tbone_steak", "weight": 10, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cow_hide", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.oak_logs", "weight": 5, "count": 2},   # wiki
            {"obj": "obj.logs", "weight": 5, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 15, "count": "60..80"},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": "80..100"},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": "100..120"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 15, "clue": "beginner"},   # wiki
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 40, "clue": "easy"},   # wiki
        {"obj": "obj.cowbosspet", "num": 1, "den": 1000},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Werewolf."""
template = "melee"
npc_ids = [2593, 2594, 2595, 2596, 2597, 2598, 2599, 2600, 2601, 2602, 2603, 2604, 2605, 2606, 2607, 2608, 2609, 2610, 2611, 2612]
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 70, "strength": 70, "defence": 70, "hitpoints": 100, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 60, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 100.0, "category": 'Werewolves', "masters": ['vannaka']}   # wiki
examine = 'Eek! A werewolf!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6536    # werewolf_update_attack
block_anim = 6538     # werewolf_update_defend
death_anim = 6537     # werewolf_update_death
death_anim_ticks = 7
extra_anims = {'werewolf_update_throw_stick': 6547}   # db — review for spec use

# drops VERIFY (scraper): shared gem denominator 256 != main total 512
drops = {
    "always": [
        {"obj": "obj.wolf_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 512,
        "entries": [
            {"obj": "obj.steel_axe", "weight": 25, "count": 1},   # wiki
            {"obj": "obj.steel_scimitar", "weight": 32, "count": 1},   # wiki
            {"obj": "obj.steel_full_helm", "weight": 15, "count": 1},   # wiki
            {"obj": "obj.mithril_chainbody", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.mithril_sq_shield", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.raw_chicken", "weight": 10, "count": 5},   # wiki
            {"obj": "obj.raw_beef", "weight": 10, "count": 5},   # wiki
            {"obj": "obj.raw_bear_meat", "weight": 10, "count": 5},   # wiki
            {"obj": "obj.jug_wine", "weight": 20, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 80, "count": 10},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 90},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 120},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 222},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 364},   # wiki
            {"obj": "obj.grey_wolf_fur", "weight": 100, "count": 1},   # wiki
            {"obj": "obj.werewolve_fur", "weight": 100, "count": 1},   # wiki
            {"nothing": True, "weight": 2},   # wiki
            {"shared": "herb", "weight": 3},   # wiki
            {"shared": "gem", "weight": 1},   # wiki  VERIFY: access den 256 != total
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_werewolf_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 128, "clue": "easy"},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 512, "clue": "medium"},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vyrewatch."""
template = "melee"
npc_ids = [8256, 8257, 8258, 8259]
max_hit = 8                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 80, "strength": 75, "defence": 75, "hitpoints": 75, "magic": 75, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 90.0, "category": 'Vampyres', "masters": ['mazchna', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'An evil, bloodsucking vampyre.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4701    # myq3_vampire_grounded_attack
block_anim = 4704     # myq3_vampire_grounded_defend_female
death_anim = 4708     # myq3_vampire_grounded_death
death_anim_ticks = 3
extra_anims = {'myq3_vampire_grounded_defend_male': 4705}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.vampire_dust"},   # wiki
    ],
    "main": {
        "total": 96,
        "entries": [
            {"obj": "obj.rune_dagger", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.adamant_platelegs", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_platelegs", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mithril_axe", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.deathrune", "weight": 10, "count": "4..12"},   # wiki
            {"obj": "obj.bloodrune", "weight": 10, "count": "4..12"},   # wiki
            {"obj": "obj.naturerune", "weight": 10, "count": "6..14"},   # wiki
            {"obj": "obj.adamant_arrow", "weight": 4, "count": "8..16"},   # wiki
            {"obj": "obj.rune_javelin", "weight": 2, "count": "5..15"},   # wiki
            {"obj": "obj.adamantite_ore", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.coal", "weight": 4, "count": 6},   # wiki
            {"obj": "obj.runite_bar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mortmyremushroom", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.yew_logs", "weight": 2, "count": 4},   # wiki
            {"obj": "obj.hollow_bark", "weight": 4, "count": "4..8"},   # wiki
            {"obj": "obj.coins", "weight": 15, "count": "100..1000"},   # wiki
            {"shared": "herb", "weight": 1},   # wiki
            {"shared": "seed", "weight": 1},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.opal_bolttips", "num": 9, "den": 5376, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_jade", "num": 3, "den": 5376, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_redtopaz", "num": 3, "den": 5376, "count": "4..10"},   # wiki
            {"obj": "obj.pearl_bolttips", "num": 9, "den": 5376, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_sapphire", "num": 3, "den": 5376, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_emerald", "num": 5, "den": 5376, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_ruby", "num": 6, "den": 5376, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_diamond", "num": 9, "den": 5376, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_dragonstone", "num": 6, "den": 5376, "count": "4..10"},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "num": 3, "den": 5376, "count": "4..10"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

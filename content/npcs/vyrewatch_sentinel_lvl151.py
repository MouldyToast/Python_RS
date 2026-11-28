# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vyrewatch Sentinel."""
# classification: wiki attack_style override ('slash')
template = "melee"
npc_ids = [9756, 9757, 9758, 9759, 9760, 9761, 9762, 9763]
max_hit = 17                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 120, "strength": 160, "defence": 180, "hitpoints": 150, "magic": 120, "ranged": 120}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 100, "dstandard": 100, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 150.0, "category": 'Vampyres', "masters": ['mazchna', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A deadly, bloodsucking vampyre.'   # wiki

drops = {
    "always": [
        {"obj": "obj.vampire_dust"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 93,
        "entries": [
            {"obj": "obj.rune_dagger", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.adamant_platelegs", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.deathrune", "weight": 10, "count": "6..10"},   # wiki
            {"obj": "obj.bloodrune", "weight": 10, "count": "8..16"},   # wiki
            {"obj": "obj.naturerune", "weight": 10, "count": "6..11"},   # wiki
            {"obj": "obj.rune_arrow", "weight": 4, "count": "4..10"},   # wiki
            {"obj": "obj.rune_javelin", "weight": 2, "count": "5..15"},   # wiki
            {"obj": "obj.cert_hollow_bark", "weight": 4, "count": "4..8", "noted": True},   # wiki
            {"obj": "obj.cert_coal", "weight": 4, "count": 8, "noted": True},   # wiki
            {"obj": "obj.runite_bar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.cert_yew_logs", "weight": 2, "count": 6, "noted": True},   # wiki
            {"obj": "obj.runite_ore", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 21, "count": "100..1000"},   # wiki
            {"shared": "herb", "weight": 1},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.opal_bolttips", "num": 9, "den": 5208, "count": "6..14"},   # wiki
            {"obj": "obj.xbows_bolt_tips_jade", "num": 3, "den": 5208, "count": "6..14"},   # wiki
            {"obj": "obj.xbows_bolt_tips_redtopaz", "num": 3, "den": 5208, "count": "6..14"},   # wiki
            {"obj": "obj.pearl_bolttips", "num": 9, "den": 5208, "count": "6..14"},   # wiki
            {"obj": "obj.xbows_bolt_tips_sapphire", "num": 3, "den": 5208, "count": "6..14"},   # wiki
            {"obj": "obj.xbows_bolt_tips_emerald", "num": 5, "den": 5208, "count": "6..14"},   # wiki
            {"obj": "obj.xbows_bolt_tips_ruby", "num": 6, "den": 5208, "count": "6..14"},   # wiki
            {"obj": "obj.xbows_bolt_tips_diamond", "num": 9, "den": 5208, "count": "6..14"},   # wiki
            {"obj": "obj.xbows_bolt_tips_dragonstone", "num": 6, "den": 5208, "count": "6..14"},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "num": 3, "den": 5208, "count": "6..14"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 100, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

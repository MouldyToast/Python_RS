# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vorkath — BOSS. TODO: port from OpenRune (content/bosses/... sitting 6)."""
template = "boss"
npc_ids = [8061]
attack_style = 'slash, magic, ranged, dragonfire'        # wiki
# max_hit above is first of wiki "30 (Magic), 32 (Ranged), 32 (Melee), 80 (Dragonfire), 121 (Dragonfire Bomb/Special), 41 (Rapid Fire/Special)" (multi-style)   VERIFY
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 40)   # wiki
stats = {"attack": 560, "strength": 308, "defence": 214, "hitpoints": 750, "magic": 150, "ranged": 308}   # wiki
bonuses = {"attbns": 16, "strbns": 0, "amagic": 150, "mbns": 56, "arange": 78, "rngbns": 0, "dstab": 26, "dslash": 108, "dcrush": 108, "dmagic": 240, "dlight": 26, "dstandard": 26, "dheavy": 26}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 750.0, "category": 'Blue Dragons, Zombies, Bosses', "masters": ['turael', 'spria', 'mazchna', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
examine = "This won't be fun."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7951    # ds2_vorkath_attack_melee
block_anim = 7954     # ds2_vorkath_defend_up
death_anim = 7949     # ds2_vorkath_death
death_anim_ticks = 7
extra_anims = {'ds2_vorkath_spawn': 7950, 'ds2_vorkath_ranged': 7952, 'ds2_vorkath_stomp': 7953, 'ds2_vorkath_defend_idle': 7955, 'ds2_vorkath_defend_down': 7956, 'ds2_vorkath_ranged_up': 7960}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.dragon_bones_superior", "count": 2},   # cache param_46 (= wiki)
        {"obj": "obj.dragonhide_blue", "count": 2},   # wiki  VERIFY: cache param_46=dragon_bones_superior
    ],
    "main": {
        "total": 150,
        "entries": [
            {"obj": "obj.rune_longsword", "weight": 5, "count": "2..3", "rolls": 2},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 5, "count": "2..3", "rolls": 2},   # wiki
            {"obj": "obj.cert_battlestaff", "weight": 4, "count": "5..15", "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.dragon_battleaxe", "weight": 2, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.dragon_longsword", "weight": 2, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.dragon_platelegs", "weight": 2, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.dragon_plateskirt", "weight": 2, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.chaosrune", "weight": 6, "count": "250..350", "rolls": 2},   # wiki
            {"obj": "obj.deathrune", "weight": 6, "count": "200..300", "rolls": 2},   # wiki
            {"obj": "obj.wrathrune", "weight": 3, "count": "30..60", "rolls": 2},   # wiki
            {"obj": "obj.cert_dragonhide_blue", "weight": 8, "count": "25..30", "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_dragonhide_green", "weight": 7, "count": "25..30", "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_dragonhide_red", "weight": 7, "count": "20..25", "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_dragonhide_black", "weight": 7, "count": "15..25", "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.dragon_bolts_unfeathered", "weight": 8, "count": "50..100", "rolls": 2},   # wiki
            {"obj": "obj.xbows_bolt_tips_dragonstone", "weight": 5, "count": "11..25", "rolls": 2},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "weight": 4, "count": "5..10", "rolls": 2},   # wiki
            {"obj": "obj.rune_dart_tip", "weight": 3, "count": "75..100", "rolls": 2},   # wiki
            {"obj": "obj.dragon_dart_tip", "weight": 6, "count": "10..50", "rolls": 2},   # wiki
            {"obj": "obj.dragon_arrowheads", "weight": 3, "count": "25..50", "rolls": 2},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 7, "count": "10..30", "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": "20000..80000", "rolls": 2},   # wiki
            {"obj": "obj.cert_grapes", "weight": 5, "count": "250..300", "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 5, "count": 50, "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_dragon_bones", "weight": 4, "count": "15..20", "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_diamond", "weight": 4, "count": "10..20", "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.cert_dragonstone", "weight": 3, "count": "2..3", "noted": True, "rolls": 2},   # wiki
            {"obj": "obj.wrath_talisman", "weight": 3, "count": 1, "rolls": 2},   # wiki
            {"shared": "rareDrop", "weight": 5},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.xbows_bolt_tips_diamond", "num": 25, "den": 2730, "count": "25..30"},   # wiki
            {"obj": "obj.xbows_bolt_tips_emerald", "num": 20, "den": 2730, "count": "25..30"},   # wiki
            {"obj": "obj.xbows_bolt_tips_ruby", "num": 20, "den": 2730, "count": "25..30"},   # wiki
            {"obj": "obj.xbows_bolt_tips_dragonstone", "num": 14, "den": 2730, "count": "25..30"},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "num": 7, "den": 2730, "count": "25..30"},   # wiki
            {"obj": "obj.xbows_bolt_tips_sapphire", "num": 5, "den": 2730, "count": "25..30"},   # wiki
            {"obj": "obj.cert_raw_shark", "num": 3, "den": 300, "count": "35..55", "noted": True},   # wiki
            {"obj": "obj.shark_lure", "num": 3, "den": 300, "count": "70..110", "rolls": 2},   # wiki
            {"obj": "obj.cert_mantaray", "num": 2, "den": 300, "count": "35..55", "noted": True},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.scaly_bluehide", "num": 1, "den": 10},   # wiki
        {"obj": "obj.cert_skinpaste", "num": 1, "den": 50},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 65, "clue": "elite"},   # wiki
        {"obj": "obj.dragonbone_necklace", "num": 1, "den": 1000},   # wiki
        {"obj": "obj.jar_of_decay", "num": 1, "den": 3000},   # wiki
        {"obj": "obj.vorkathpet", "num": 1, "den": 3000},   # wiki
        {"obj": "obj.dragonfire_visage", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.skeletal_visage", "num": 1, "den": 5000},   # wiki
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

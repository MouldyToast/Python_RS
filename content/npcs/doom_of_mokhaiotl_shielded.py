# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Doom of Mokhaiotl (Shielded) — spell caster."""
template = "spell_caster"
npc_ids = [14708]
spell = "fire_wave"          # inferred: wiki max_hit=99        VERIFY
max_hit = 99                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'melee, magic, ranged'        # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 300, "strength": 190, "defence": 90, "hitpoints": 625, "magic": 275, "ranged": 110}   # wiki
bonuses = {"attbns": 210, "strbns": 45, "amagic": 125, "mbns": 30, "arange": 120, "rngbns": 50, "dstab": 300, "dslash": 300, "dcrush": 60, "dmagic": 160, "dlight": 160, "dstandard": 160, "dheavy": 160}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Bosses'}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
xp_bonus = 62.5   # wiki
examine = "It's protecting itself with a demonic shield!"   # wiki

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Demon tear' (conditional — see wiki raritynotes)
drops = {
    "main": {
        "total": 104,
        "entries": [
            {"obj": "obj.cert_dragon_med_helm", "weight": 5, "count": 1, "noted": True},   # wiki
            {"obj": "obj.cert_dragon_platelegs", "weight": 1, "count": "2..4", "noted": True},   # wiki
            {"obj": "obj.cert_mystic_earth_staff", "weight": 5, "count": 1, "noted": True},   # wiki
            {"obj": "obj.cert_rune_pickaxe", "weight": 5, "count": "1..3", "noted": True},   # wiki
            {"obj": "obj.deathrune", "weight": 5, "count": "50..70"},   # wiki
            {"obj": "obj.chaosrune", "weight": 5, "count": "50..70"},   # wiki
            {"obj": "obj.earthrune", "weight": 5, "count": "500..1000"},   # wiki
            {"obj": "obj.firerune", "weight": 5, "count": "500..1000"},   # wiki
            {"obj": "obj.mcannonball", "weight": 5, "count": "200..600"},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite_tipped_onyx", "weight": 5, "count": "5..15"},   # wiki
            {"obj": "obj.cert_coal", "weight": 5, "count": "15..50", "noted": True},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 5, "count": "20..60", "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 5, "count": "3..6", "noted": True},   # wiki
            {"obj": "obj.celastrus_tree_seed", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 2, "count": "1..3"},   # wiki
            {"obj": "obj.spirit_tree_seed", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.cosmic_soul_catalyst", "weight": 5, "count": "151..400"},   # wiki
            {"obj": "obj.dragon_dart_tip", "weight": 5, "count": "30..90"},   # wiki
            {"obj": "obj.sun_kissed_bone", "weight": 5, "count": "18..75"},   # wiki
            # {"weight": 1, "count": 1},  # VERIFY unresolved: wiki name 'Tooth half of key (moon key)'
            {"obj": "obj.demon_tear", "weight": 7, "count": "100..300"},   # wiki
            {"obj": "obj.dom_teleport_item", "weight": 7, "count": "1..2"},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.avernic_treads", "num": 1, "den": 1350},   # wiki
            {"obj": "obj.cert_eye_of_ayak_uncharged", "num": 1, "den": 2000, "noted": True},   # wiki
            {"obj": "obj.mokhaiotl_cloth", "num": 1, "den": 2500},   # wiki
            {"obj": "obj.cert_raw_shark", "num": 10, "den": 312, "count": "20..35", "noted": True},   # wiki
            {"obj": "obj.shark_lure", "num": 5, "den": 312, "count": "40..70"},   # wiki
            {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 75},   # wiki
            {"obj": "obj.dompet", "num": 1, "den": 1000},   # wiki
        ],
    },
}

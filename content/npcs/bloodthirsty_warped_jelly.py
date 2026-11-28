# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty Warped Jelly."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [12571]
max_hit = 28                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 300, "strength": 270, "defence": 250, "hitpoints": 330, "magic": 270, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 2200.0, "category": 'Jellies', "masters": ['vannaka', 'chaeldar', 'konar']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "I don't think you're ready for this jelly."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1586    # jelly_attack
block_anim = 1585     # jelly_defend
death_anim = 1587     # jelly_death
death_anim_ticks = 3

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (hard)' (conditional — see wiki raritynotes)
drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.adamant_battleaxe", "weight": 11, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.black_2h_sword", "weight": 5, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_axe", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_2h_sword", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.mithril_armoured_boots", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.chaosrune", "weight": 5, "count": 45, "rolls": 9},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": 15, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 27, "count": 44, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 27, "count": 102, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 9, "count": 220, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 11, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 460, "rolls": 9},   # wiki
            {"obj": "obj.lobster", "weight": 16, "count": 2, "rolls": 9},   # wiki
            {"obj": "obj.gold_bar", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.thread", "weight": 1, "count": 10, "rolls": 9},   # wiki
            {"shared": "gem", "weight": 4},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.cert_raw_lobster", "num": 5, "den": 136, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_snape_grass", "num": 10, "den": 136, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.irit_seed", "num": 10, "den": 136, "count": "10..15"},   # wiki
            {"obj": "obj.cert_unicorn_horn", "num": 5, "den": 136, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_limpwurt_root", "num": 10, "den": 136, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_yew_logs", "num": 15, "den": 136, "count": "70..90", "noted": True},   # wiki
            {"obj": "obj.cert_raw_monkfish", "num": 15, "den": 136, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_white_berries", "num": 20, "den": 136, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.kwuarm_seed", "num": 30, "den": 136, "count": "8..15"},   # wiki
            {"obj": "obj.ranarr_seed", "num": 16, "den": 136, "count": "8..15"},   # wiki
        ],
    },
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty Repugnant spectre — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [12574]
spell = "fire_wave"          # inferred: cb=335        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 220, "hitpoints": 380, "magic": 380, "ranged": 1}   # wiki
slayer = {"category": 'Aberrant Spectres', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
xp_bonus = 7.5   # wiki
examine = "I'd smell better after completing 3145 laps of an agility course dressed as a monkey."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6368    # giant_champion_attack
block_anim = 6370     # giant_champion_defend
death_anim = 6369     # giant_champion_death
death_anim_ticks = 7

# drops VERIFY (scraper): shared herb: unparseable access rate ''
# drops VERIFY (scraper): shared rareSeed: unparseable access rate ''
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (hard)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): shared herb denominator 128 != main total 405
# drops VERIFY (scraper): shared rareSeed denominator 128 != main total 405
# drops VERIFY (scraper): shared gem denominator 128 != main total 405
# drops VERIFY (scraper): main weights sum 499 > modal denominator 405; total widened
drops = {
    "main": {
        "total": 499,
        "entries": [
            {"obj": "obj.cert_raw_lobster", "weight": 5, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_snape_grass", "weight": 10, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.irit_seed", "weight": 10, "count": "10..15"},   # wiki
            {"obj": "obj.cert_unicorn_horn", "weight": 5, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_limpwurt_root", "weight": 10, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_yew_logs", "weight": 15, "count": "70..90", "noted": True},   # wiki
            {"obj": "obj.cert_raw_monkfish", "weight": 15, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_white_berries", "weight": 20, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.kwuarm_seed", "weight": 30, "count": "8..15"},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 30, "count": "8..15"},   # wiki
            {"obj": "obj.cert_blue_dragon_scale", "weight": 25, "count": "20..40", "noted": True},   # wiki
            {"obj": "obj.cert_raw_shark", "weight": 20, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_red_spiders_eggs", "weight": 25, "count": "40..60", "noted": True},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 35, "count": "30..50", "noted": True},   # wiki
            {"obj": "obj.cert_wine_of_zamorak", "weight": 30, "count": "30..50", "noted": True},   # wiki
            {"obj": "obj.dwarf_weed_seed", "weight": 40, "count": "5..8"},   # wiki
            {"obj": "obj.snapdragon_seed", "weight": 40, "count": "5..8"},   # wiki
            {"obj": "obj.cert_raw_mantaray", "weight": 30, "count": "40..60", "noted": True},   # wiki
            {"obj": "obj.toadflax_seed", "weight": 10, "count": "5..8"},   # wiki
            {"shared": "herb", "weight": 46, "count": "1..3"},   # wiki  VERIFY: access den 128 != total
            {"shared": "rareSeed", "weight": 16},   # wiki  VERIFY: access den 128 != total
            {"shared": "gem", "weight": 32},   # wiki  VERIFY: access den 128 != total
        ],
        "separate_rolls": [
            {"obj": "obj.battlestaff", "num": 5, "den": 128, "rolls": 9},   # wiki
            {"obj": "obj.black_platelegs", "num": 5, "den": 128, "rolls": 9},   # wiki
            {"obj": "obj.mithril_battleaxe", "num": 5, "den": 128, "rolls": 9},   # wiki
            {"obj": "obj.rune_full_helm", "num": 2, "den": 128, "rolls": 9},   # wiki
            {"obj": "obj.lava_battlestaff", "num": 1, "den": 128, "rolls": 9},   # wiki
            {"obj": "obj.rune_chainbody", "num": 1, "den": 128, "rolls": 9},   # wiki
            {"obj": "obj.limpwurt_seed", "num": 10, "den": 128, "count": "3..11", "rolls": 9},   # wiki
            {"obj": "obj.adamantite_ore", "num": 5, "den": 128, "rolls": 9},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.mystic_robe_bottom_dark", "num": 1, "den": 512},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

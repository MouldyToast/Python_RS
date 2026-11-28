# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty spectre — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [12573]
spell = "fire_wave"          # inferred: cb=253        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 180, "hitpoints": 250, "magic": 300, "ranged": 1}   # wiki
slayer = {"category": 'Aberrant Spectres', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = "I'd smell better after completing 3145 laps of an agility course dressed as a monkey."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6368    # giant_champion_attack
block_anim = 6370     # giant_champion_defend
death_anim = 6369     # giant_champion_death
death_anim_ticks = 7

# drops VERIFY (scraper): shared herb: unparseable access rate ''
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (hard)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): shared herb denominator 128 != main total 315
# drops VERIFY (scraper): shared rareSeed denominator 128 != main total 315
# drops VERIFY (scraper): shared gem denominator 128 != main total 315
# drops VERIFY (scraper): main weights sum 417 > modal denominator 315; total widened
drops = {
    "main": {
        "total": 417,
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
            {"obj": "obj.dwarf_weed_seed", "weight": 30, "count": "5..8"},   # wiki
            {"shared": "herb", "weight": 78, "count": "1..3"},   # wiki  VERIFY: access den 128 != total
            {"shared": "rareSeed", "weight": 19},   # wiki  VERIFY: access den 128 != total
            {"shared": "gem", "weight": 5},   # wiki  VERIFY: access den 128 != total
        ],
        "separate_rolls": [
            {"obj": "obj.steel_axe", "num": 3, "den": 128, "rolls": 9},   # wiki
            {"obj": "obj.mithril_kiteshield", "num": 1, "den": 128, "rolls": 9},   # wiki
            {"obj": "obj.lava_battlestaff", "num": 1, "den": 128, "rolls": 9},   # wiki
            {"obj": "obj.adamant_platelegs", "num": 1, "den": 128, "rolls": 9},   # wiki
            {"obj": "obj.rune_full_helm", "num": 1, "den": 128, "rolls": 9},   # wiki
            {"obj": "obj.mystic_robe_bottom_dark", "num": 1, "den": 512, "rolls": 9},   # wiki
            {"obj": "obj.coins", "num": 1, "den": 128, "count": 460, "rolls": 9},   # wiki
            # {"num": 18, "den": 128, "rolls": 9},  # VERIFY unresolved: wiki name 'Nothing'
        ],
    },
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

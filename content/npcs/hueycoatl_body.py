# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Hueycoatl body — spell caster."""
template = "spell_caster"
npc_ids = [14017]
spell = "wind_blast"          # inferred: wiki max_hit=13        VERIFY
max_hit = 13                    # wiki
attack_rate = 0                # cache param_14
attack_style = 'none'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 60)   # wiki
stats = {"attack": 150, "strength": 50, "defence": 125, "hitpoints": 250, "magic": 50, "ranged": 50}   # wiki
bonuses = {"attbns": 100, "strbns": 50, "amagic": 200, "mbns": 50, "arange": 250, "rngbns": 50, "dstab": 100, "dslash": 100, "dcrush": 0, "dmagic": 200, "dlight": 350, "dstandard": 350, "dheavy": 350}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 15.0   # wiki
examine = "There's a monster in this mountain..."   # wiki

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # wiki
    ],
    "main": {
        "total": 68,
        "entries": [
            {"obj": "obj.cert_rune_mace", "weight": 3, "count": "1..26", "noted": True},   # wiki
            {"obj": "obj.cert_rune_scimitar", "weight": 3, "count": "1..20", "noted": True},   # wiki
            {"obj": "obj.cert_rune_plateskirt", "weight": 2, "count": "1..20", "noted": True},   # wiki
            {"obj": "obj.cert_adamant_platebody", "weight": 3, "count": "1..30", "noted": True},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": "22..450"},   # wiki
            {"obj": "obj.earthrune", "weight": 2, "count": "150..3000"},   # wiki
            {"obj": "obj.cosmicrune", "weight": 2, "count": "20..400"},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": "20..400"},   # wiki
            {"obj": "obj.lantadyme_seed", "weight": 2, "count": "3..60"},   # wiki
            {"obj": "obj.huasca_seed", "weight": 2, "count": "1..20"},   # wiki
            {"obj": "obj.toadflax_seed", "weight": 2, "count": "2..40"},   # wiki
            {"obj": "obj.torstol_seed", "weight": 2, "count": "1..20"},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 2, "count": "1..20"},   # wiki
            {"obj": "obj.avantoe_seed", "weight": 3, "count": "1..20"},   # wiki
            {"obj": "obj.kwuarm_seed", "weight": 3, "count": "1..20"},   # wiki
            {"obj": "obj.soiled_page", "weight": 5, "count": "4..80"},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_adamantite_unfeathered", "weight": 3, "count": "15..300"},   # wiki
            {"obj": "obj.cert_air_orb", "weight": 3, "count": "4..80", "noted": True},   # wiki
            {"obj": "obj.cert_raw_shark", "weight": 3, "count": "9..180", "noted": True},   # wiki
            {"obj": "obj.sunfiresplinter", "weight": 3, "count": "17..350"},   # wiki
            {"obj": "obj.cert_sun_kissed_bone", "weight": 3, "count": "5..100", "noted": True},   # wiki
            {"obj": "obj.cert_dragon_bones", "weight": 3, "count": "2..40", "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 2, "count": "6..120", "noted": True},   # wiki
            {"obj": "obj.mcannonball", "weight": 3, "count": "60..1200"},   # wiki
            {"obj": "obj.rune_dart_tip", "weight": 2, "count": "6..120"},   # wiki
            {"obj": "obj.cert_limpwurt_root", "weight": 2, "count": "10..200", "noted": True},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.dragonhunter_wand", "num": 1, "den": 105},   # wiki
            {"obj": "obj.huey_hide", "num": 11, "den": 315, "count": 3},   # wiki
            {"obj": "obj.tome_of_earth_uncharged", "num": 1, "den": 90},   # wiki
        ],
    },
    "tertiary": [
        # {"num": 1, "den": 75},  # VERIFY unresolved: wiki name 'Tooth half of key (moon key)'
        {"obj": "obj.hueypet", "num": 1, "den": 400},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 50, "clue": "hard"},   # wiki
    ],
}

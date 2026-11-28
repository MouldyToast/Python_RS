# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Chaos Elemental."""
# classification: low confidence  VERIFY
template = "boss"
spec = None  # hand-written spec in content/bosses/
npc_ids = [2054]
max_hit = 28                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic, ranged, melee (crush?)'        # wiki
respawn = 14                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 50)   # wiki
stats = {"attack": 270, "strength": 270, "defence": 270, "hitpoints": 250, "magic": 270, "ranged": 270}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 70, "dslash": 70, "dcrush": 70, "dmagic": 70, "dlight": 70, "dstandard": 70, "dheavy": 70}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 268.75, "category": 'Bosses', "masters": ['krystilia', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 7.5   # wiki
examine = 'pUre A cHaOs of crEatuRe!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3146    # chaoselemental_attack
block_anim = 3144     # chaoselemental_ready (idle fallback)
death_anim = 3147     # chaoselemental_death
death_anim_ticks = 3

drops = {
    "pre_roll": [
        {"obj": "obj.dragon_pickaxe", "num": 1, "den": 256},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.rune_dart", "weight": 5, "count": 100},   # wiki
            {"obj": "obj.rune_platelegs", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_plateskirt", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_2h_sword", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_battleaxe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mystic_air_staff", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mystic_water_staff", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mystic_earth_staff", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mystic_fire_staff", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.dragon_dagger", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.dragon_2h_sword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.dragon_platelegs", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.dragon_plateskirt", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.chaosrune", "weight": 8, "count": "300..500"},   # wiki
            {"obj": "obj.bloodrune", "weight": 8, "count": "100..250"},   # wiki
            {"obj": "obj.rune_arrow", "weight": 5, "count": 150},   # wiki
            {"obj": "obj.cert_unidentified_ranarr", "weight": 4, "count": "5..8", "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_snapdragon", "weight": 4, "count": "5..8", "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_avantoe", "weight": 3, "count": "5..8", "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_kwuarm", "weight": 3, "count": "5..8", "noted": True},   # wiki
            {"obj": "obj.cert_coal", "weight": 5, "count": "75..150", "noted": True},   # wiki
            {"obj": "obj.cert_plank_mahogany", "weight": 5, "count": "8..16", "noted": True},   # wiki
            {"obj": "obj.cert_runite_bar", "weight": 4, "count": "3..5", "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 4, "count": "8..12", "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": "20005..29995"},   # wiki
            {"obj": "obj.blighted_sack_icebarrage", "weight": 5, "count": "20..40"},   # wiki
            {"obj": "obj.cert_blighted_karambwan", "weight": 4, "count": "15..25", "noted": True},   # wiki
            {"obj": "obj.cert_blighted_anglerfish", "weight": 4, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.tablet_wildycrabs", "weight": 2, "count": 2},   # wiki
            {"shared": "rareDrop", "weight": 8},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.blighted_anglerfish", "num": 1, "den": 5, "count": 2},   # wiki
            {"obj": "obj.blighted_karambwan", "num": 1, "den": 5, "count": 3},   # wiki
            {"obj": "obj.blighted_4dose2restore", "num": 1, "den": 5},   # wiki
            {"obj": "obj.dragon_bones", "num": 1, "den": 5},   # wiki
            {"obj": "obj.1dose2combat", "num": 1, "den": 5},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.weapon_poison++", "num": 10, "den": 128},   # wiki
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 200, "clue": "elite"},   # wiki
        {"obj": "obj.chaoselepet", "num": 1, "den": 300},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

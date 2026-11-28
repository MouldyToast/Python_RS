# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Earthen Nagua."""
template = "melee"
npc_ids = [14420, 14421]
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
# max_hit above is first of wiki "13 total, [7+6]" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 15)   # wiki
stats = {"attack": 120, "strength": 120, "defence": 40, "hitpoints": 160, "magic": 40, "ranged": 1}   # wiki
bonuses = {"attbns": 100, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 60, "dlight": 150, "dstandard": 150, "dheavy": 150}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 165.0, "category": 'Lesser Nagua', "masters": ['chaeldar', 'konar']}   # wiki
xp_bonus = 7.5   # wiki
examine = 'Strong, sharp and dangerous.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 12291   # npc_djinn_earth01_attack01
block_anim = 12287    # npc_djinn_earth01_idle01 (idle fallback)
death_anim = 12295    # npc_djinn_earth01_death01
attack_sounds = ['synth_10512', 'synth_10511', 'synth_10509', 'synth_10505']
death_sounds = ['synth_10513']
extra_anims = {'npc_djinn_earth01_attack02': 12292}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Reward casket (elite)' (conditional — see wiki raritynotes)
drops = {
    "main": {
        "total": 32,
        "entries": [
            {"obj": "obj.chaosrune", "weight": 3, "count": "8..20"},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": "8..15"},   # wiki
            {"obj": "obj.deathrune", "weight": 2, "count": "8..13"},   # wiki
            {"obj": "obj.cert_iron_ore", "weight": 4, "count": "8..15", "noted": True},   # wiki
            {"obj": "obj.cert_coal", "weight": 3, "count": "8..15", "noted": True},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 2, "count": "4..8", "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 2, "count": "1..2", "noted": True},   # wiki
            {"obj": "obj.cert_softclay", "weight": 3, "count": "5..10", "noted": True},   # wiki
            {"obj": "obj.blessed_bone_shard", "weight": 2, "count": "20..40"},   # wiki
            {"obj": "obj.cert_earth_orb", "weight": 1, "count": "1..2", "noted": True},   # wiki
            {"obj": "obj.earth_talisman", "weight": 1, "count": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.earthrune", "num": 75, "den": 1264, "count": "10..19"},   # wiki
            {"obj": "obj.earthrune", "num": 111, "den": 1264, "count": "20..30"},   # wiki
            {"obj": "obj.earthrune", "num": 51, "den": 1264, "count": "31..50"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.earthbound_tecpatl", "num": 1, "den": 400},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

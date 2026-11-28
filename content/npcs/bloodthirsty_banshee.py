# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty banshee."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [12540]
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 65, "strength": 61, "defence": 56, "hitpoints": 61, "magic": 1, "ranged": 1}   # wiki
slayer = {"category": 'Banshees', "masters": ['turael', 'spria', 'mazchna', 'vannaka', 'chaeldar']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Scream if you want to go faster.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7547    # screaming_banshee_attack
block_anim = 7546     # screaming_banshee_defend
death_anim = 7548     # screaming_banshee_death
death_anim_ticks = 2

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (easy)' (conditional — see wiki raritynotes)
drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.iron_mace", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.iron_dagger", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.iron_kiteshield", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.airrune", "weight": 3, "count": 3, "rolls": 9},   # wiki
            {"obj": "obj.cosmicrune", "weight": 3, "count": 2, "rolls": 9},   # wiki
            {"obj": "obj.chaosrune", "weight": 2, "count": 3, "rolls": 9},   # wiki
            {"obj": "obj.firerune", "weight": 1, "count": 7, "rolls": 9},   # wiki
            {"obj": "obj.chaosrune", "weight": 1, "count": 7, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 13, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 26, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 35, "rolls": 9},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 22, "count": 13, "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.fishing_bait", "weight": 22, "count": 15, "rolls": 9},   # wiki
            {"obj": "obj.fishing_bait", "weight": 5, "count": 7, "rolls": 9},   # wiki
            {"obj": "obj.eye_of_newt", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.iron_ore", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"shared": "herb", "weight": 34},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.cert_raw_lobster", "num": 5, "den": 40, "count": "60..80", "noted": True},   # wiki
            {"obj": "obj.cert_snape_grass", "num": 10, "den": 40, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.irit_seed", "num": 10, "den": 40, "count": "10..15"},   # wiki
            {"obj": "obj.cert_unicorn_horn", "num": 5, "den": 40, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.cert_limpwurt_root", "num": 10, "den": 40, "count": "60..150", "noted": True},   # wiki
            {"obj": "obj.mystic_gloves_dark", "num": 1, "den": 512, "rolls": 9},   # wiki
        ],
    },
}

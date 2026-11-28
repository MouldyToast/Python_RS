# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Brine rat."""
template = "melee"
npc_ids = [4501]
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 30                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 70, "strength": 79, "defence": 40, "hitpoints": 50, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 50.0, "category": 'Brine Rats, Rats', "masters": ['turael', 'spria', 'vannaka', 'chaeldar', 'konar', 'nieve']}   # wiki
examine = 'Eww, a bald rat!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6117    # olaf2_brine_rat_attack
block_anim = 6116     # olaf2_brine_rat_defend
death_anim = 6115     # olaf2_brine_rat_death
death_anim_ticks = 4

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.raw_rat_meat"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.deathrune", "weight": 18, "count": 7},   # wiki
            {"obj": "obj.airrune", "weight": 2, "count": 18},   # wiki
            {"obj": "obj.earthrune", "weight": 6, "count": 10},   # wiki
            {"obj": "obj.earthrune", "weight": 2, "count": 18},   # wiki
            {"obj": "obj.earthrune", "weight": 4, "count": 36},   # wiki
            {"obj": "obj.waterrune", "weight": 3, "count": 10},   # wiki
            {"obj": "obj.waterrune", "weight": 2, "count": 18},   # wiki
            {"obj": "obj.bloodrune", "weight": 2, "count": 4},   # wiki
            {"obj": "obj.cert_raw_lobster", "weight": 6, "count": 10, "noted": True},   # wiki
            {"obj": "obj.cert_raw_shark", "weight": 6, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_raw_rat_meat", "weight": 2, "count": 18, "noted": True},   # wiki
            {"obj": "obj.cert_raw_pike", "weight": 2, "count": 18, "noted": True},   # wiki
            {"obj": "obj.cert_raw_shark", "weight": 2, "count": 8, "noted": True},   # wiki
            {"obj": "obj.raw_swordfish", "weight": 2, "count": 9},   # wiki
            {"obj": "obj.raw_shark", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 21, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 16, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 9, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 29},   # wiki
            {"nothing": True, "weight": 16},   # wiki
            {"obj": "obj.water_talisman", "weight": 3, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.olaf2_brine_sabre", "num": 1, "den": 512},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.rag_rat_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 128, "clue": "medium"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

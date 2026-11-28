# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Cave kraken — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [492]
spell = "wind_blast"          # inferred: wiki max_hit=13        VERIFY
max_hit = 13                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'magic'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 150, "hitpoints": 125, "magic": 120, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": -63, "dlight": 100, "dstandard": 100, "dheavy": 100}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 125.0, "category": 'Cave Kraken', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False}   # wiki
examine = "Kraken' good time!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3991    # swan_queen_attack
block_anim = 3990     # swan_queen_defend
death_anim = 3993     # swan_queen_death
death_anim_ticks = 4

# drops VERIFY (scraper): main weight rounded: 'Rune med helm' 6.5/200 -> 6
drops = {
    "main": {
        "total": 200,
        "entries": [
            {"obj": "obj.staff_of_water", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.adamant_spear", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_warhammer", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.battlestaff", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.water_battlestaff", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.mystic_water_staff", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.tots_uncharged", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.steamrune", "weight": 6, "count": 7},   # wiki
            {"obj": "obj.waterrune", "weight": 10, "count": 15},   # wiki
            {"obj": "obj.waterrune", "weight": 10, "count": 30},   # wiki
            {"obj": "obj.waterrune", "weight": 10, "count": 75},   # wiki
            {"obj": "obj.firerune", "weight": 10, "count": 30},   # wiki
            {"obj": "obj.deathrune", "weight": 16, "count": 30},   # wiki
            {"obj": "obj.chaosrune", "weight": 16, "count": 50},   # wiki
            {"obj": "obj.bloodrune", "weight": 8, "count": 5},   # wiki
            {"obj": "obj.old_boot", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.swamp_tar", "weight": 4, "count": 60},   # wiki
            {"nothing": True, "weight": 4},   # wiki
            {"obj": "obj.cert_seaweed", "weight": 6, "count": 30, "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "120..300"},   # wiki
            {"obj": "obj.cert_raw_lobster", "weight": 4, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_water_orb", "weight": 4, "count": 2, "noted": True},   # wiki
            {"obj": "obj.oystershell", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.swordfish", "weight": 6, "count": 2},   # wiki
            {"obj": "obj.shark", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.cert_antidote++4", "weight": 6, "count": 1, "noted": True},   # wiki
            {"obj": "obj.cert_vial_water", "weight": 4, "count": 50, "noted": True},   # wiki
            {"obj": "obj.water_talisman", "weight": 4, "count": 1},   # wiki
            {"shared": "herb", "weight": 6},   # wiki
            {"shared": "rareSeed", "weight": 6},   # wiki
            {"shared": "gem", "weight": 6},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.bucket_empty", "num": 1, "den": 240},   # wiki
            {"obj": "obj.kraken_tentacle", "num": 1, "den": 1200},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 100, "clue": "hard"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 1200, "clue": "elite"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Kraken — spell caster."""
template = "spell_caster"
npc_ids = [494]
spell = "fire_wave"          # inferred: wiki max_hit=28        VERIFY
max_hit = 28                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'typeless magic'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 255, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 50, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 130, "dlight": 300, "dstandard": 300, "dheavy": 300}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 255.0, "category": 'Cave Kraken, Bosses', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
examine = "We'll fight, until world's end."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3991    # swan_queen_attack
block_anim = 3990     # swan_queen_defend
death_anim = 3993     # swan_queen_death
death_anim_ticks = 4

# drops VERIFY (scraper): main weight rounded: 'Rusty sword' 1.75/128 -> 2
drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.mystic_water_staff", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_warhammer", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_longsword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mystic_robe_top", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mystic_robe_bottom", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.waterrune", "weight": 10, "count": 400},   # wiki
            {"obj": "obj.mistrune", "weight": 4, "count": 100},   # wiki
            {"obj": "obj.chaosrune", "weight": 10, "count": 200},   # wiki
            {"obj": "obj.deathrune", "weight": 10, "count": 150},   # wiki
            {"obj": "obj.bloodrune", "weight": 10, "count": 60},   # wiki
            {"obj": "obj.soulrune", "weight": 7, "count": 50},   # wiki
            {"obj": "obj.watermelon_seed", "weight": 3, "count": 24},   # wiki
            {"obj": "obj.torstol_seed", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.magic_tree_seed", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.cert_seaweed", "weight": 3, "count": 125, "noted": True},   # wiki
            {"obj": "obj.cert_battlestaff", "weight": 4, "count": 10, "noted": True},   # wiki
            {"obj": "obj.cert_stafforb", "weight": 2, "count": 50, "noted": True},   # wiki
            {"obj": "obj.cert_diamond", "weight": 1, "count": 8, "noted": True},   # wiki
            {"obj": "obj.cert_plank_oak", "weight": 3, "count": 60, "noted": True},   # wiki
            {"obj": "obj.runite_bar", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.cert_raw_shark", "weight": 2, "count": 50, "noted": True},   # wiki
            {"obj": "obj.cert_raw_monkfish", "weight": 2, "count": 100, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_snapdragon", "weight": 2, "count": 6, "noted": True},   # wiki
            {"obj": "obj.coins", "weight": 15, "count": "10000..19999"},   # wiki
            {"obj": "obj.shark", "weight": 7, "count": 5},   # wiki
            {"obj": "obj.pirate_boots", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.sanfew_salve_4_dose", "weight": 4, "count": 2},   # wiki
            {"obj": "obj.edible_seaweed", "weight": 3, "count": 5},   # wiki
            {"obj": "obj.harpoon", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.bucket_empty", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.crystal_key", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.digsitesword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.cert_antidote++4", "weight": 2, "count": 2, "noted": True},   # wiki
            {"obj": "obj.dragonstone_ring", "weight": 1, "count": 1},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.tots", "num": 1, "den": 512},   # wiki
            {"obj": "obj.kraken_tentacle", "num": 1, "den": 400},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 500, "clue": "elite"},   # wiki
        {"obj": "obj.jar_of_dirt", "num": 1, "den": 1000},   # wiki
        {"obj": "obj.krakenpet", "num": 1, "den": 3000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

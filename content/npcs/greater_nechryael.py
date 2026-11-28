# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Greater Nechryael."""
template = "melee"
npc_ids = [7278, 11240]
max_hit = 21                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 15                   # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 197, "strength": 197, "defence": 85, "hitpoints": 205, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 50, "dcrush": 50, "dmagic": 0, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 210.0, "category": 'Nechryael', "masters": ['krystilia', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 2.5   # wiki
examine = 'An evil death demon.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1528    # demons_attack
block_anim = 1531     # demons_parry
death_anim = 1530     # demons_death
death_anim_ticks = 2

# drops VERIFY (scraper): shared rareSeed: unparseable access rate ''
drops = {
    "always": [
        {"obj": "obj.malicious_ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.adamant_kiteshield", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.rune_axe", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.rune_sq_shield", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.adamant_battleaxe", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mystic_air_staff", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_armoured_boots", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.deathrune", "weight": 12, "count": 23},   # wiki
            {"obj": "obj.bloodrune", "weight": 10, "count": 20},   # wiki
            {"obj": "obj.chaosrune", "weight": 10, "count": 50},   # wiki
            {"obj": "obj.airrune", "weight": 6, "count": 150},   # wiki
            {"obj": "obj.soulrune", "weight": 5, "count": 25},   # wiki
            {"obj": "obj.lobster", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": "2000..2500"},   # wiki
            {"obj": "obj.cert_gold_bar", "weight": 7, "count": 5, "noted": True},   # wiki
            {"obj": "obj.tuna", "weight": 6, "count": 2},   # wiki
            {"obj": "obj.cert_wine_of_zamorak", "weight": 2, "count": 3, "noted": True},   # wiki
            {"shared": "herb", "weight": 7},   # wiki
            {"shared": "rareSeed", "weight": 5},   # wiki
            {"shared": "gem", "weight": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.prif_crystal_shard", "num": 1, "den": 24, "count": "3..5"},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

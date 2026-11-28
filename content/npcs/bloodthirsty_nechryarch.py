# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bloodthirsty Nechryarch."""
template = "melee"
npc_ids = [12582]
max_hit = 40                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 465, "strength": 390, "defence": 140, "hitpoints": 480, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 30, "dcrush": 30, "dmagic": 0, "dlight": 30, "dstandard": 30, "dheavy": 30}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 5040.0, "category": 'Nechryael', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
xp_bonus = 2.5   # wiki
examine = 'The arch demon of death.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6368    # giant_champion_attack
block_anim = 6370     # giant_champion_defend
death_anim = 6369     # giant_champion_death
death_anim_ticks = 7

# drops VERIFY (scraper): shared rareSeed: unparseable access rate ''
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (hard)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): main weight rounded: 'Coins' 10.5/116 -> 10
# drops VERIFY (scraper): main weight rounded: 'Coins' 2.5/116 -> 2
# drops VERIFY (scraper): shared rareSeed: unparseable access rate ''
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (hard)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.malicious_ashes"},   # cache param_46 (= wiki)
        {"obj": "obj.malicious_ashes"},   # cache param_46 (= wiki)
        {"obj": "obj.prif_crystal_shard"},   # wiki  VERIFY: cache param_46=malicious_ashes
    ],
    "main": {
        # VERIFY: weights sum 238 > scraper total 128 — total widened. Likely a multi-dropversion merge (duplicate
        # rows dilute each version's rates proportionally; hand-tune if this NPC matters).
        "total": 238,
        "entries": [
            {"obj": "obj.adamant_platelegs", "weight": 4, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_2h_sword", "weight": 4, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_kiteshield", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_armoured_boots", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.chaosrune", "weight": 8, "count": 37, "rolls": 9},   # wiki
            {"obj": "obj.deathrune", "weight": 6, "count": 5, "rolls": 9},   # wiki
            {"obj": "obj.deathrune", "weight": 6, "count": 10, "rolls": 9},   # wiki
            {"obj": "obj.lawrune", "weight": 5, "count": "25..35", "rolls": 9},   # wiki
            {"obj": "obj.bloodrune", "weight": 4, "count": "15..20", "rolls": 9},   # wiki
            {"obj": "obj.limpwurt_seed", "weight": 6, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 13, "count": "1000..1499", "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": "1500..2000", "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": "2500..2999", "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": "3000..3500", "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": "500..999", "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 5000, "rolls": 9},   # wiki
            {"obj": "obj.cert_softclay", "weight": 4, "count": 25, "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.tuna", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_kiteshield", "weight": 7, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_axe", "weight": 7, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_sq_shield", "weight": 7, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.adamant_battleaxe", "weight": 5, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_med_helm", "weight": 4, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 3, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.mystic_air_staff", "weight": 2, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_armoured_boots", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 1, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.deathrune", "weight": 12, "count": 23, "rolls": 9},   # wiki
            {"obj": "obj.bloodrune", "weight": 10, "count": 20, "rolls": 9},   # wiki
            {"obj": "obj.chaosrune", "weight": 10, "count": 50, "rolls": 9},   # wiki
            {"obj": "obj.airrune", "weight": 6, "count": 150, "rolls": 9},   # wiki
            {"obj": "obj.soulrune", "weight": 5, "count": 25, "rolls": 9},   # wiki
            {"obj": "obj.lobster", "weight": 10, "count": 1, "rolls": 9},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": "2000..2500", "rolls": 9},   # wiki
            {"obj": "obj.cert_gold_bar", "weight": 7, "count": 5, "noted": True, "rolls": 9},   # wiki
            {"obj": "obj.tuna", "weight": 6, "count": 2, "rolls": 9},   # wiki
            {"obj": "obj.cert_wine_of_zamorak", "weight": 2, "count": 3, "noted": True, "rolls": 9},   # wiki
            {"shared": "rareSeed", "weight": 18},   # wiki
            {"shared": "rareDrop", "weight": 1},   # wiki
            {"shared": "herb", "weight": 7},   # wiki
            {"shared": "rareSeed", "weight": 5},   # wiki
            {"shared": "gem", "weight": 3},   # wiki
        ],
    },
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

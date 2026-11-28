# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Vitreous Chilled Jelly."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [15501]
max_hit = 19                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 30)   # wiki
stats = {"attack": 200, "strength": 180, "defence": 250, "hitpoints": 220, "magic": 180, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 2200.0, "category": 'Jellies', "masters": ['vannaka', 'chaeldar', 'konar']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "I don't think you're ready for this jelly."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1586    # jelly_attack
block_anim = 1585     # jelly_defend
death_anim = 1587     # jelly_death
death_anim_ticks = 3

# drops VERIFY (scraper): tertiary row skipped, unparseable rarity: 'Frozen tear' rarity='Rare'
drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.adamant_battleaxe", "weight": 11, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.black_2h_sword", "weight": 5, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_axe", "weight": 3, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_2h_sword", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.mithril_armoured_boots", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.chaosrune", "weight": 5, "count": 45, "rolls": 3},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": 15, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 27, "count": 44, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 27, "count": 102, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 9, "count": 220, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 11, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 460, "rolls": 3},   # wiki
            {"obj": "obj.lobster", "weight": 16, "count": 2, "rolls": 3},   # wiki
            {"obj": "obj.gold_bar", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.thread", "weight": 1, "count": 10, "rolls": 3},   # wiki
            {"shared": "gem", "weight": 4},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 10, "den": 64, "clue": "hard"},   # wiki
        # {"num": 1, "den": 200},  # VERIFY unresolved: wiki name 'Tooth half of key (moon key)'
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

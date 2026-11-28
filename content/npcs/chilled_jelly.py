# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Chilled jelly."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [13799]
max_hit = 10                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magical melee'        # wiki
respawn = 15                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 95, "strength": 90, "defence": 70, "hitpoints": 140, "magic": 95, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 140.0, "category": 'Jellies', "masters": ['vannaka', 'chaeldar', 'konar']}   # wiki
examine = 'Needs cream...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1586    # jelly_attack
block_anim = 1585     # jelly_defend
death_anim = 1587     # jelly_death
death_anim_ticks = 3

# drops VERIFY (scraper): tertiary row skipped, unparseable rarity: 'Frozen tear' rarity='Rare'
# drops VERIFY (scraper): shared gem denominator 32 != main total 128
drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.adamant_battleaxe", "weight": 11, "count": 1},   # wiki
            {"obj": "obj.black_2h_sword", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.adamant_axe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.adamant_2h_sword", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.mithril_armoured_boots", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.chaosrune", "weight": 5, "count": 45},   # wiki
            {"obj": "obj.deathrune", "weight": 3, "count": 15},   # wiki
            {"obj": "obj.coins", "weight": 27, "count": 44},   # wiki
            {"obj": "obj.coins", "weight": 27, "count": 102},   # wiki
            {"obj": "obj.coins", "weight": 9, "count": 220},   # wiki
            {"obj": "obj.coins", "weight": 6, "count": 11},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": 460},   # wiki
            {"obj": "obj.lobster", "weight": 16, "count": 2},   # wiki
            {"obj": "obj.gold_bar", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.thread", "weight": 1, "count": 10},   # wiki
            {"shared": "gem", "weight": 1},   # wiki  VERIFY: access den 32 != total
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 64, "clue": "hard"},   # wiki
        # {"num": 1, "den": 504},  # VERIFY unresolved: wiki name 'Tooth half of key (moon key)'
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Aberrant spectre — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [2, 3, 4, 5, 6, 7]
spell = "fire_strike"          # inferred: wiki max_hit=8        VERIFY
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
# max_hit above is first of wiki "8, 14 (without Nose peg)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 50)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 90, "hitpoints": 90, "magic": 105, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 20, "dmagic": 0, "dlight": 15, "dheavy": 15}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 90.0, "category": 'Aberrant Spectres', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'A very smelly ghost.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1507    # specter_attack
block_anim = 1509     # specter_parry
death_anim = 1508     # specter_death
death_anim_ticks = 2

# drops VERIFY (scraper): shared herb: unparseable access rate ''
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Reward casket (elite)' (conditional — see wiki raritynotes)
drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_axe", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.mithril_kiteshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.lava_battlestaff", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_platelegs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 460},   # wiki
            {"nothing": True, "weight": 18},   # wiki
            {"shared": "herb", "weight": 78, "count": "1..3"},   # wiki
            {"shared": "rareSeed", "weight": 19},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.mystic_robe_bottom_dark", "num": 1, "den": 512},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

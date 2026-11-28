# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Deviant spectre — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [7279]
spell = "fire_strike"          # inferred: wiki max_hit=8        VERIFY
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
# max_hit above is first of wiki "8, 14 (without Nose peg)" (multi-style)   VERIFY
respawn = 15                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 90, "hitpoints": 190, "magic": 205, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 80, "dslash": 80, "dcrush": 80, "dmagic": 0, "dlight": 85, "dstandard": 85, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 194.5, "category": 'Aberrant Spectres', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = 2.5   # wiki
examine = 'A very smelly ghost.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1507    # specter_attack
block_anim = 1509     # specter_parry
death_anim = 1508     # specter_death
death_anim_ticks = 2

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Reward casket (elite)' (conditional — see wiki raritynotes)
drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.battlestaff", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.black_platelegs", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.mithril_battleaxe", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.lava_battlestaff", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.limpwurt_seed", "weight": 10, "count": "3..11"},   # wiki
            {"obj": "obj.adamantite_ore", "weight": 5, "count": 1},   # wiki
            {"shared": "herb", "weight": 46, "count": "1..3"},   # wiki
            {"shared": "rareSeed", "weight": 16},   # wiki
            {"shared": "gem", "weight": 32},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.mystic_robe_bottom_dark", "num": 1, "den": 512},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

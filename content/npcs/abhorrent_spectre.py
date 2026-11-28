# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Abhorrent spectre — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [7402]
spell = "fire_wave"          # inferred: wiki max_hit=31        VERIFY
max_hit = 31                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 50)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 180, "hitpoints": 250, "magic": 300, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 40, "dslash": 40, "dcrush": 40, "dmagic": 0, "dlight": 30, "dstandard": -30, "dheavy": 30}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 2500.0, "category": 'Aberrant Spectres', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "I'd smell better after completing 3145 laps of an agility course dressed as a monkey."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6368    # giant_champion_attack
block_anim = 6370     # giant_champion_defend
death_anim = 6369     # giant_champion_death
death_anim_ticks = 7

# drops VERIFY (scraper): shared herb: unparseable access rate ''
drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.steel_axe", "weight": 3, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.mithril_kiteshield", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.lava_battlestaff", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_platelegs", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.coins", "weight": 1, "count": 460, "rolls": 3},   # wiki
            {"nothing": True, "weight": 18},   # wiki
            {"shared": "herb", "weight": 78, "count": "1..3"},   # wiki
            {"shared": "rareSeed", "weight": 19},   # wiki
            {"shared": "gem", "weight": 5},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.mystic_robe_bottom_dark", "num": 1, "den": 512, "rolls": 3},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 10, "den": 128, "clue": "hard"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

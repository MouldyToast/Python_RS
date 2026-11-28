# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Repugnant spectre — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [7403]
spell = "fire_wave"          # inferred: wiki max_hit=39        VERIFY
max_hit = 39                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = False             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 40)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 220, "hitpoints": 380, "magic": 380, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 120, "dslash": 120, "dcrush": 120, "dmagic": 0, "dlight": 115, "dstandard": 115, "dheavy": 115}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 4085.0, "category": 'Aberrant Spectres', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 7.5   # wiki
examine = "I'd smell better after completing 3145 laps of an agility course dressed as a monkey."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6368    # giant_champion_attack
block_anim = 6370     # giant_champion_defend
death_anim = 6369     # giant_champion_death
death_anim_ticks = 7

drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.battlestaff", "weight": 5, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.black_platelegs", "weight": 5, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.mithril_battleaxe", "weight": 5, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_full_helm", "weight": 2, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.lava_battlestaff", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.limpwurt_seed", "weight": 10, "count": "3..11", "rolls": 3},   # wiki
            {"obj": "obj.adamantite_ore", "weight": 5, "count": 1, "rolls": 3},   # wiki
            {"shared": "herb", "weight": 46, "count": "1..3"},   # wiki
            {"shared": "rareSeed", "weight": 16},   # wiki
            {"shared": "gem", "weight": 32},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 10, "den": 128, "clue": "hard"},   # wiki
        {"obj": "obj.mystic_robe_bottom_dark", "num": 1, "den": 512},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

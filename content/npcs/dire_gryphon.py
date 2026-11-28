# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dire gryphon."""
template = "melee"
npc_ids = [14859]
max_hit = 20                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 50)   # wiki
stats = {"attack": 160, "strength": 190, "defence": 100, "hitpoints": 280, "magic": 60, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 20, "dcrush": 40, "dmagic": 150, "dlight": 60, "dstandard": 60, "dheavy": 60}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 2800.0, "category": 'Gryphons', "masters": ['Vannaka', 'Chaeldar', 'Nieve', 'Duradel']}   # wiki
examine = 'A vicious predator, strong enough to hook and rip the shells off the largest tortugans.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 12551   # gryphon_melee_attack01
block_anim = 12547    # gryphon_idle01 (idle fallback)
death_anim = 12556    # gryphon_death01
attack_sounds = ['synth_10790', 'synth_10789']
death_sounds = ['synth_10787', 'synth_10785', 'synth_10786']
extra_anims = {'gryphon_boss_spawn01': 12546, 'gryphon_boss_melee_attack01': 12552, 'gryphon_boss_ranged01': 12554, 'gryphon_boss_death01': 12557, 'gryphon_whirlwind_spawn01': 12558, 'gryphon_whirlwind_spawn_idle': 12559, 'gryphon_whirlwind_spawn_to_lvl1': 12560}   # db — review for spec use

# drops VERIFY (scraper): clue (hard): unparseable rarity 'Unknown'
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.gryphon_feather", "count": "1..3"},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.onion", "weight": 10, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.strawberry", "weight": 10, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.watermelon", "weight": 10, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.raw_lobster", "weight": 10, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.raw_swordfish", "weight": 10, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.raw_shark", "weight": 8, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.potato", "weight": 8, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.cabbage", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.tomato", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.sweetcorn", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.coral_elkhorn_frag", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.coral_pillar_frag", "weight": 1, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.gryphon_feather", "weight": 17, "count": "10..25", "rolls": 3},   # wiki
            {"obj": "obj.mithril_cannonball", "weight": 6, "count": "8..12", "rolls": 3},   # wiki
            {"obj": "obj.basket_empty", "weight": 4, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.sack_empty", "weight": 4, "count": 1, "rolls": 3},   # wiki
            {"obj": "obj.adamant_cannonball", "weight": 2, "count": "5..9", "rolls": 3},   # wiki
            {"shared": "seed", "weight": 12},   # wiki
            {"shared": "herb", "weight": 11},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.horn_of_plenty_uncharged", "num": 1, "den": 1000},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Mummy."""
template = "melee"
npc_ids = [720, 721, 722, 723, 725, 726, 727, 728]
max_hit = 24                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 90, "strength": 90, "defence": 90, "hitpoints": 90, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 90, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 90, "dslash": 90, "dcrush": 90, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A tightly-wrapped monster.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5549    # mummy_update_civillian_attack
block_anim = 5550     # mummy_update_civillian_defend
death_anim = 5555     # mummy_update_death
death_anim_ticks = 5

drops = {
    "always": [
        {"obj": "obj.ashes"},   # wiki
    ],
    "main": {
        "total": 513,
        "entries": [
            {"obj": "obj.rune_sq_shield", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_scimitar", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.staff_of_zaros", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.gold_ring", "weight": 40, "count": 1},   # wiki
            {"obj": "obj.unstrung_gold_amulet", "weight": 25, "count": 1},   # wiki
            {"obj": "obj.gold_necklace", "weight": 20, "count": 1},   # wiki
            {"obj": "obj.sapphire_necklace", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.sapphire_ring", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.unstrung_emerald_amulet", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.emerald_ring", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.ring_of_dueling_1", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 36},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 95},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 106},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 183},   # wiki
            {"obj": "obj.coins", "weight": 20, "count": 222},   # wiki
            {"obj": "obj.coins", "weight": 17, "count": 46},   # wiki
            {"obj": "obj.coins", "weight": 10, "count": 472},   # wiki
            {"obj": "obj.swamp_tar", "weight": 30, "count": 1},   # wiki
            {"obj": "obj.gold_ore", "weight": 100, "count": 1},   # wiki
            {"obj": "obj.silk", "weight": 40, "count": 1},   # wiki
            {"obj": "obj.papyrus", "weight": 44, "count": 1},   # wiki
            {"obj": "obj.casket", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.gold_bar", "weight": 20, "count": 1},   # wiki
            {"nothing": True, "weight": 2},   # wiki
            {"shared": "herb", "weight": 3},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 513, "clue": "medium"},   # wiki
    ],
}

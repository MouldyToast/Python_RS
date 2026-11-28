# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Black Guard."""
template = "melee"
npc_ids = [6046, 6047, 6048, 6049]
max_hit = 8                    # wiki
attack_rate = 3                # cache param_14
attack_style = 'crush'        # wiki
respawn = 30                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 40, "strength": 45, "defence": 45, "hitpoints": 40, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 30, "strbns": 30, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 40, "dslash": 40, "dcrush": 40, "dmagic": 0, "dlight": 40, "dstandard": 40, "dheavy": 40}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 40.0, "category": 'Dwarves', "masters": ['turael', 'spria']}   # wiki
examine = 'A member of the Black Guard, a special division of the dwarven army.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 99      # dwarf_attack
block_anim = 100      # dwarf_block
death_anim = 102      # dwarf_death
death_anim_ticks = 1
extra_anims = {'dwarf_stone_throw_launch': 922, 'dwarf_crossbow_attack': 7863}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.bronze_warhammer", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.iron_warhammer", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.steel_warhammer", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.black_warhammer", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.copper_ore", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.tin_ore", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.iron_ore", "weight": 3, "count": 2},   # wiki
            {"obj": "obj.coins", "weight": 45, "count": 15},   # wiki
            {"obj": "obj.coins", "weight": 5, "count": 17},   # wiki
            {"obj": "obj.coins", "weight": 9, "count": 22},   # wiki
            {"obj": "obj.coins", "weight": 3, "count": 27},   # wiki
            {"obj": "obj.beer", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.keg_of_beer", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.cake", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.bucket_water", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.ring_mould", "weight": 1, "count": 1},   # wiki
            {"shared": "herb", "weight": 2},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 128, "clue": "medium"},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Basilisk Youngling."""
template = "melee"
npc_ids = [9282]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 25, "strength": 40, "defence": 70, "hitpoints": 60, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 0, "dmagic": 20, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 60.0, "category": 'Basilisks', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = 'The young eyes of evil.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1546    # basilisk_attack
block_anim = 1547     # basilisk_defend
death_anim = 1548     # basilisk_death
death_anim_ticks = 2
extra_anims = {'basilisk_knight_melee': 8499, 'basilisk_knight_magic': 8500, 'basilisk_knight_death': 8501}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.vikingexile_letter"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.rag_baby_basilisk_bone", "num": 1, "den": 4},   # wiki
    ],
}

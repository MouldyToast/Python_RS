# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""TzHaar-Hur."""
template = "melee"
npc_ids = [2161, 2162, 2163, 2164, 2165, 2166, 7682, 7683, 7684, 7685, 7686, 7687]
max_hit = 7                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 60, "strength": 60, "defence": 60, "hitpoints": 80, "magic": 80, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 80.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
examine = 'Looks like a craftsman of some kind.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2609    # thzaar_unarmed_attack
block_anim = 2605     # thzaar_parry
death_anim = 2607     # thzaar_death
death_anim_ticks = 2
extra_anims = {'thzaar_staff_parry': 2606, 'thzaar_staff_death': 2608, 'thzaar_armed_attack': 2610, 'thzaar_ring_attack': 2611, 'thzaar_staff_attack': 2612, 'thzaar_magic_attack': 2613}   # db — review for spec use

drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.chisel", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.hammer", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.jug_empty", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.knife", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.pot_empty", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.tzhaar_token", "weight": 64, "count": "1..16"},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.uncut_sapphire", "num": 16, "den": 2048},   # wiki
            {"obj": "obj.uncut_emerald", "num": 8, "den": 2048},   # wiki
            {"obj": "obj.uncut_ruby", "num": 4, "den": 2048},   # wiki
            {"obj": "obj.uncut_diamond", "num": 1, "den": 2048},   # wiki
            # {"num": 355, "den": 2048},  # VERIFY unresolved: wiki name 'Nothing'
        ],
    },
}

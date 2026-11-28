# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""TzHaar-Ket."""
template = "melee"
npc_ids = [2173, 2174, 2175, 2176, 2177, 2178, 2179]
max_hit = 15                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 120, "strength": 140, "defence": 120, "hitpoints": 140, "magic": 40, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 140.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
examine = 'Must be a guard or something.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2609    # thzaar_unarmed_attack
block_anim = 2605     # thzaar_parry
death_anim = 2607     # thzaar_death
death_anim_ticks = 2
extra_anims = {'thzaar_staff_parry': 2606, 'thzaar_staff_death': 2608, 'thzaar_armed_attack': 2610, 'thzaar_ring_attack': 2611, 'thzaar_staff_attack': 2612, 'thzaar_magic_attack': 2613}   # db — review for spec use

drops = {
    "main": {
        "total": 512,
        "entries": [
            {"obj": "obj.tzhaar_maul", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.tzhaar_spikeshield", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.tzhaar_cape_obsidian", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.uncut_sapphire", "weight": 16, "count": 1},   # wiki
            {"obj": "obj.uncut_emerald", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.uncut_ruby", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.uncut_diamond", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.tzhaar_token", "weight": 160, "count": "1..64"},   # wiki
        ],
        "separate_rolls": [
            # {"num": 1280, "den": 2048},  # VERIFY unresolved: wiki name 'Nothing'
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_tzhaar", "num": 1, "den": 35},   # wiki
    ],
}

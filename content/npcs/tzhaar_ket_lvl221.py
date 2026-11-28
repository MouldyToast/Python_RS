# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""TzHaar-Ket."""
template = "melee"
npc_ids = [7679]
max_hit = 19                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 200, "strength": 180, "defence": 190, "hitpoints": 200, "magic": 40, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 200.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
examine = 'One of the stronger guards of Mor Ul Rek.'   # wiki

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
            {"obj": "obj.uncut_ruby", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.uncut_diamond", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "weight": 10, "count": "1..4"},   # wiki
            {"obj": "obj.tzhaar_token", "weight": 192, "count": "20..83"},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.obsidian_helmet", "num": 1, "den": 2000},   # wiki
            {"obj": "obj.obsidian_platebody", "num": 1, "den": 2000},   # wiki
            {"obj": "obj.obsidian_platelegs", "num": 1, "den": 2000},   # wiki
            # {"num": 1096, "den": 2048},  # VERIFY unresolved: wiki name 'Nothing'
        ],
    },
    "tertiary": [
        {"obj": "obj.arceuus_corpse_tzhaar", "num": 1, "den": 25},   # wiki
    ],
}

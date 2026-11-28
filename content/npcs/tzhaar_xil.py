# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""TzHaar-Xil."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [2167, 2168, 2169, 2170, 2171, 2172]
max_hit = 11                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 140, "strength": 100, "defence": 100, "hitpoints": 120, "magic": 40, "ranged": 120}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 120.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
examine = "Doesn't look very social."   # wiki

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
            {"obj": "obj.uncut_sapphire", "weight": 16, "count": 1},   # wiki
            {"obj": "obj.uncut_emerald", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.uncut_ruby", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.uncut_diamond", "weight": 1, "count": 1},   # wiki
            {"nothing": True, "weight": 195},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.tzhaar_throwingring", "num": 4, "den": 2048, "count": "10..29"},   # wiki
            {"obj": "obj.tzhaar_splitsword", "num": 3, "den": 2048},   # wiki
            {"obj": "obj.tzhaar_knife", "num": 3, "den": 2048},   # wiki
            {"obj": "obj.tzhaar_cape_obsidian", "num": 6, "den": 2048},   # wiki
            {"obj": "obj.tzhaar_token", "num": 72, "den": 128, "count": "1..32"},   # wiki
        ],
    },
}

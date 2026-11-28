# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""TzHaar-Mej."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [2159]
attack_rate = 5                # cache param_14
attack_style = 'magic, crush'        # wiki
# max_hit above is first of wiki "13 Magic, 9 Melee" (multi-style)   VERIFY
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 80, "strength": 80, "defence": 80, "hitpoints": 100, "magic": 120, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 100.0, "category": 'TzHaar', "masters": ['chaeldar', 'nieve', 'duradel']}   # wiki
examine = 'Appears to be some kind of mystic.'   # wiki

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
            {"obj": "obj.earthrune", "weight": 4, "count": 25},   # wiki
            {"obj": "obj.firerune", "weight": 4, "count": 25},   # wiki
            {"obj": "obj.airrune", "weight": 4, "count": 25},   # wiki
            {"obj": "obj.chaosrune", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.naturerune", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.deathrune", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.tzhaar_token", "weight": 62, "count": "1..21"},   # wiki
            {"obj": "obj.tzhaar_token", "weight": 2, "count": 22},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.tzhaar_cape_obsidian", "num": 1, "den": 4096},   # wiki
            {"obj": "obj.tzhaar_staff", "num": 1, "den": 4096},   # wiki
            {"obj": "obj.uncut_sapphire", "num": 16, "den": 2048},   # wiki
            {"obj": "obj.uncut_emerald", "num": 8, "den": 2048},   # wiki
            {"obj": "obj.uncut_ruby", "num": 4, "den": 2048},   # wiki
            {"obj": "obj.uncut_diamond", "num": 1, "den": 2048},   # wiki
            # {"num": 707, "den": 2048},  # VERIFY unresolved: wiki name 'Nothing'
        ],
    },
}

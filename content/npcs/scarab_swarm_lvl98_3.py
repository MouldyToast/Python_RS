# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Scarab Swarm."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [11509]
max_hit = 1                    # wiki
attack_rate = 1                # cache param_14
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 90, "dstandard": 90, "dheavy": 90}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 1.0, "category": 'Scabarites'}   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1948    # scarab_attack
block_anim = 1946     # scarab_parry

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}

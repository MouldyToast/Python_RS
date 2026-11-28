# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Scarab Swarm."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [1782, 4192]
max_hit = 1                    # wiki
attack_rate = 1                # cache param_14
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 255, "strength": 5, "defence": 30, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 90, "dslash": 90, "dcrush": 5, "dmagic": 90, "dlight": 90, "dstandard": 90, "dheavy": 90}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 1.0, "category": 'Scabarites', "masters": ['nieve']}   # wiki
poisonous = {"damage": 3}   # wiki — poisons the player on hit
examine = "I think they're some kind of beetle."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1948    # scarab_attack
block_anim = 1946     # scarab_parry

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}

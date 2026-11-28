# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Rabbit."""
template = "melee"
npc_ids = [1852, 1853]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 20)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 1, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": -47, "strbns": -42, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Aww, how cute.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6090    # rabbit_update_attack
block_anim = 6091     # rabbit_update_defend
death_anim = 6092     # rabbit_update_death
death_anim_ticks = 3
extra_anims = {'rabbit_update_walk_projanim': 6093}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.raw_rabbit"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.rag_rabbit_bone", "num": 1, "den": 4},   # wiki
    ],
}

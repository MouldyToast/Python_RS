# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Rabbit."""
template = "melee"
npc_ids = [3420, 3421, 3422, 3664, 3665, 12851, 12852, 12853]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 20)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 5, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": -47, "strbns": -42, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -42, "dslash": -42, "dcrush": -42, "dmagic": -42, "dlight": -42, "dstandard": -42, "dheavy": -42}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A cute bunny rabbit.'   # wiki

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

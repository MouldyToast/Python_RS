# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bunny."""
template = "melee"
npc_ids = [3902, 3903]
max_hit = 0                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 5, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": -47, "strbns": -42, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -42, "dslash": -42, "dcrush": -42, "dmagic": -42, "dlight": -42, "dstandard": -42, "dheavy": -42}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Hoppity, hoppity.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1245    # rabbit_attack
block_anim = 1244     # rabbit_block
death_anim = 1246     # rabbit_death
death_anim_ticks = 1
extra_anims = {'rabbit_update_attack': 6090, 'rabbit_update_defend': 6091, 'rabbit_update_death': 6092, 'rabbit_update_walk_projanim': 6093}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.raw_rabbit"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.rag_rabbit_bone", "num": 1, "den": 4},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Evil Creature."""
template = "melee"
npc_ids = [12477]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}

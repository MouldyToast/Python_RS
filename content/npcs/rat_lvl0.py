# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Rat."""
template = "melee"
npc_ids = [4594, 13624]
max_hit = 0                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 30                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": -42, "dstandard": -42, "dheavy": -42}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 2.0, "category": 'Rats'}   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2705    # mouse_attack
block_anim = 2706     # mouse_defend
death_anim = 2707     # mouse_death
death_anim_ticks = 3

# drops VERIFY (scraper): tertiary 'Always' row kept out: "Rat's tail" (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.rag_rat_bone", "num": 1, "den": 4},   # wiki
    ],
}

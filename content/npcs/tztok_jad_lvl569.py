# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""TzTok-Jad."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [15574, 15699]
attack_rate = 8                # wiki attack_speed
attack_style = 'stab, magic, ranged'        # wiki
# max_hit above is first of wiki "97 (Melee), 97 (Ranged), 95 (Magic)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 25250.0, "category": 'TzHaar'}   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2655    # lordmagmus_attack
block_anim = 2653     # lordmagmus_defend
death_anim = 2654     # lordmagmus_death
death_anim_ticks = 5
extra_anims = {'lordmagmus_smash': 2652, 'lordmagmus_fire': 2656}   # db — review for spec use

drops = {
    "tertiary": [
        {"obj": "obj.jad_pet", "num": 1, "den": 200},   # wiki
    ],
}

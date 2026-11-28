# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Armoured Foe."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7750]
attack_rate = 4                # default
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 500, "strength": 420, "defence": 500, "hitpoints": 1500, "magic": 1, "ranged": 1}   # wiki
bonuses = {"dstab": 275, "dslash": 275, "dcrush": 275, "dmagic": 900}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A very dangerous and armoured foe.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4925    # bear_rework_attack
block_anim = 4927     # bear_rework_defend
death_anim = 4929     # bear_rework_death
death_anim_ticks = 3
extra_anims = {'bear_rework_cub_attack': 4926, 'bear_rework_cub_defend': 4928, 'bear_rework_cub_death': 4930}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
}

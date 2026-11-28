# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Healing totem."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [12825]
attack_rate = 4                # default
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"hitpoints": 1}   # wiki
examine = 'Good for your health.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 10828   # npc_colosseum_totem_attack_01
block_anim = 10827    # npc_colosseum_totem_idle_01 (idle fallback)
attack_sounds = ['synth_8006']

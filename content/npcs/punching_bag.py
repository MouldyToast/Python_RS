# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Punching bag."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [15191, 15192]
attack_rate = 4                # cache param_14
attributes = []                # no wiki data
elemental_weakness = None      # no wiki data
stats = {}                     # no wiki data

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13199   # sailing_shark_attack01
block_anim = 13198    # sailing_shark_idle01 (idle fallback)
death_anim = 13200    # sailing_shark_death01
attack_sounds = ['synth_10884', 'synth_10882', 'synth_10883']
death_sounds = ['synth_10875', 'synth_10874']
extra_anims = {'sailing_shark_death_loop01': 13204}   # db — review for spec use

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Acidic Bloodveld — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [16143]
spell = "fire_wave"          # inferred: wiki max_hit=50        VERIFY
max_hit = 50                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": -100, "dstandard": -100, "dheavy": -100}   # wiki (cache params win at runtime until file-first refactor)

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1552    # bloodveld_attack
block_anim = 1550     # bloodveld_defend
death_anim = 1553     # bloodveld_death
death_anim_ticks = 1
extra_anims = {'bloodveld_attack_move': 8651}   # db — review for spec use

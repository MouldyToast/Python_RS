# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Revenant pyrefiend."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [14865]
max_hit = 5                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush, ranged, magic'        # wiki
respawn = 60                   # wiki
aggressive = True             # wiki
attributes = ['undead', 'revenant']                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 48.0, "category": 'Revenants, Ghosts'}   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1582    # pyrefiend_attack
block_anim = 1581     # pyrefiend_defend
death_anim = 1580     # pyrefiend_death
death_anim_ticks = 2

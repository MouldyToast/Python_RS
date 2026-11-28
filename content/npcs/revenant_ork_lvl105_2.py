# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Revenant ork."""
template = "ranged"
npc_ids = [15182]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 20                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'slash, ranged, magic'        # wiki
respawn = 27                   # wiki
aggressive = True             # wiki
attributes = ['undead', 'revenant']                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 148, "dstandard": 148, "dheavy": 118}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 115.0, "category": 'Revenants, Ghosts'}   # wiki
xp_bonus = 10.0   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4320    # ork_update_double_grip_attack
block_anim = 4322     # ork_update_defend
death_anim = 4321     # ork_update_death
death_anim_ticks = 8

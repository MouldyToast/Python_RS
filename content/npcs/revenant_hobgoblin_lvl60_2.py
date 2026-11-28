# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Revenant hobgoblin — spell caster."""
template = "spell_caster"
npc_ids = [15178]
spell = "fire_strike"          # inferred: wiki max_hit=8        VERIFY
max_hit = 8                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash, ranged, magic'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = ['undead', 'revenant']                # wiki
elemental_weakness = ("wind", 30)   # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 50, "dstandard": 50, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 73.0, "category": 'Revenants, Ghosts'}   # wiki
xp_bonus = 2.5   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 163     # hobgoblin_attack
block_anim = 165      # hobgoblin_block
death_anim = 167      # hobgoblin_death
death_anim_ticks = 1
extra_anims = {'hobgoblin_attackunarmed': 164, 'hobgoblin_spear_attack': 4784}   # db — review for spec use

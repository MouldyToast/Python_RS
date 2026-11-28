# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""JalTok-Jad — spell caster."""
template = "spell_caster"
npc_ids = [10623]
spell = "fire_wave"          # inferred: wiki max_hit=113        VERIFY
max_hit = 113                    # wiki
attack_rate = 8                # wiki attack_speed
attack_style = 'ranged, magic, stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 350.0, "category": 'TzHaar'}   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7590    # jaltokjad_attack_melee
block_anim = 7591     # jaltokjad_defend
death_anim = 7594     # jaltokjad_death
death_anim_ticks = 6
extra_anims = {'jaltokjad_attack_magic': 7592, 'jaltokjad_attack_ranged': 7593}   # db — review for spec use

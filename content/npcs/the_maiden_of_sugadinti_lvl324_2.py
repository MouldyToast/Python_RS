# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""The Maiden of Sugadinti — spell caster."""
template = "spell_caster"
npc_ids = [10815, 10816, 10817, 10818, 10819, 15987, 15988, 15989, 15990, 15991, 15992]
spell = "wind_wave"          # inferred: wiki max_hit=18        VERIFY
max_hit = 18                    # wiki
attack_rate = 10                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8091    # maiden_attack_blood
block_anim = 8090     # maiden_idle (idle fallback)
death_anim = 8093     # maiden_death_a
death_anim_ticks = 3
attack_sounds = ['synth_4002']
death_sounds = ['synth_3955', 'synth_3942', 'synth_3958']
extra_anims = {'maiden_attack_special': 8092, 'maiden_death_b': 8094, 'maiden_spawn': 14399}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.tob_book_maiden"},   # wiki
    ],
}

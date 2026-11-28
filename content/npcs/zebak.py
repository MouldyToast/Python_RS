# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Zebak."""
# classification: low confidence  VERIFY
template = "boss"
spec = None  # hand-written spec in content/bosses/
npc_ids = [12128]
attack_rate = 7                # wiki attack_speed
attack_style = 'melee, ranged, magic'        # wiki
# max_hit above is first of wiki "38 (Melee), 16 (Magic), 16 (Ranged)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = ['amascutnpc']                # wiki
elemental_weakness = None      # wiki
stats = {}                     # no wiki data
bonuses = {"dlight": 110, "dstandard": 110, "dheavy": 110}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False}   # wiki
xp_bonus = 62.5   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9628    # npc_zebak01_attack_roar
block_anim = 9618     # npc_zebak01_idle (idle fallback)
death_anim = 9634     # npc_zebak01_death
attack_sounds = ['synth_5860', 'synth_5836', 'synth_5838', 'synth_5851', 'synth_5863']
death_sounds = ['synth_5841', 'synth_5824', 'synth_5898']
extra_anims = {'npc_zebak01_attack_melee': 9620, 'npc_zebak01_attack_melee_enraged': 9622, 'npc_zebak01_attack_ranged': 9624, 'npc_zebak01_attack_ranged_enraged': 9626, 'npc_zebak01_attack_tail': 9630, 'npc_zebak01_attack_special': 9632}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.toa_book_zebak"},   # wiki
        # {"obj": None},  # VERIFY unresolved: wiki name 'Fang (Tombs of Amascut)'
    ],
}

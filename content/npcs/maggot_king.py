# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Maggot King — spell caster."""
template = "spell_caster"
npc_ids = [15742]
spell = "fire_wave"          # inferred: cb=741        VERIFY
attack_rate = 6                # cache param_14
attack_style = 'ranged, magic, melee'        # wiki
# max_hit above is first of wiki "46 (Magic / Ranged),~55 (Melee lunge)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 80)   # wiki
stats = {"attack": 200, "strength": 250, "defence": 100, "hitpoints": 1500, "magic": 200, "ranged": 300}   # wiki
bonuses = {"attbns": 400, "strbns": 50, "amagic": 200, "mbns": 57, "arange": 200, "rngbns": 10, "dstab": 172, "dslash": 100, "dcrush": 45, "dmagic": 150, "dlight": 232, "dstandard": 158, "dheavy": 43}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 3675.0, "category": 'Bosses', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
xp_bonus = 145.0   # wiki
examine = "An unthinkable horror brought to life by Vampyrium's brutality."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13928   # npc_maggot_king_walk_forward_melee_01
block_anim = 13926    # npc_maggot_king_idle_01 (idle fallback)
death_anim = 13936    # npc_maggot_king_death_01
attack_sounds = ['synth_11829', 'synth_11830', 'synth_11831']
death_sounds = ['synth_11829', 'synth_11818', 'synth_11830', 'synth_11815', 'synth_11817', 'synth_11819']
extra_anims = {'npc_maggot_king_walk_backward_melee_01': 13930, 'npc_maggot_king_death_02': 13937, 'npc_maggot_king_death_03': 13938}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Nothing' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Stymphike tartare' rarity='Uncommon'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Dull ancient medal' rarity='Uncommon'
drops = {
    "main": {
        "total": 1500,
        "entries": [
            # {"weight": 300, "count": 1},  # VERIFY unresolved: wiki name 'Maggot egg (base)'
            # {"weight": 150, "count": 1},  # VERIFY unresolved: wiki name 'Maggot egg (sickly)'
            # {"weight": 33, "count": 1},  # VERIFY unresolved: wiki name 'Maggot egg (warm)'
            # {"weight": 6, "count": 1},  # VERIFY unresolved: wiki name 'Maggot egg (pulsating)'
            # {"weight": 3, "count": 1},  # VERIFY unresolved: wiki name 'Maggot egg (wriggling)'
            # {"weight": 1, "count": 1},  # VERIFY unresolved: wiki name 'Maggot egg (writhing)'
        ],
    },
}

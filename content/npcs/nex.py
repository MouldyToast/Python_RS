# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Nex — spell caster."""
template = "spell_caster"
npc_ids = [11278, 11280, 11281, 11282]
spell = "fire_wave"          # inferred: cb=1001        VERIFY
attack_rate = 4                # cache param_14
attack_style = 'magic, ranged, crush'        # wiki
# max_hit above is first of wiki "33 (Magic), 60 (Ranged), 27 (Melee), 50 (Smoke Dash), 50 (Shadow Smash), 80 (Blood Sacrifice), 60 (Containment), 75 (Ice Prison)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 315, "strength": 200, "defence": 260, "hitpoints": 3400, "magic": 230, "ranged": 350}   # wiki
bonuses = {"attbns": 200, "strbns": 20, "amagic": 100, "mbns": 22, "arange": 150, "rngbns": 5, "dstab": 40, "dslash": 140, "dcrush": 60, "dmagic": 300, "dlight": 190, "dstandard": 190, "dheavy": 150}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": 8}   # wiki — poisons the player on hit
xp_bonus = 100.0   # wiki
examine = 'Even the gods fear her.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9180    # nex_attack
block_anim = 9185     # nex_defend
death_anim = 9184     # nex_death
death_anim_ticks = 8
attack_sounds = ['synth_5183']
death_sounds = ['synth_5180', 'synth_5232', 'synth_5218']
extra_anims = {'nex_warrior_special': 9170, 'nex_dash_attack': 9178, 'nex_pet_attack': 9181, 'nex_smash_attack': 9186, 'nex_alternate_cast_attack': 9188, 'nex_cast_attack': 9189, 'nex_blood_siphon_spotanim': 9190, 'nex_turmoil_spotanim': 9191, 'nex_spot_soulsplit_proj': 9197, 'nex_spot_leech_proj': 9198, 'nex_spot_leech_impact': 9199, 'nex_mushroom_cloud_projanim': 9200, 'nex_mushroom_cloud_spotanim': 9201}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Air rune' rarity='Uncommon'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Fire rune' rarity='Uncommon'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Blood rune' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Death rune' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Water rune' rarity='Uncommon'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Soul rune' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Dragon bolts (unf)' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Onyx bolts (e)' rarity='Uncommon'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Steel cannonball' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Air orb' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Coal' rarity='Uncommon'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Runite ore' rarity='Uncommon'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Uncut ruby' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Uncut diamond' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Wine of zamorak' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Shark' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Prayer potion(4)' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Saradomin brew(4)' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Super restore(4)' rarity='Common'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Coins' rarity='Uncommon'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Ecumenical key shard' rarity='Common'
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 258,
        "entries": [
            {"obj": "obj.nihil_horn", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.broken_torva_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.broken_torva_chest", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.broken_torva_legs", "weight": 1, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.godwars_godsword_hilt_ancient", "num": 1, "den": 516},   # wiki
            {"obj": "obj.zaryte_vambraces", "num": 1, "den": 172},   # wiki
            {"obj": "obj.blood_essence_inactive", "num": 1, "den": 82, "count": "1..2"},   # wiki
            {"obj": "obj.rune_sword", "num": 1, "den": 209},   # wiki
            {"obj": "obj.nihil_shard", "num": 5, "den": 82, "count": "80..85"},   # wiki
            {"obj": "obj.nihil_shard", "num": 8, "den": 209, "count": "85..95"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 48, "clue": "elite"},   # wiki
        {"obj": "obj.nexpet", "num": 1, "den": 500},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Corrupted Dragon — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [9047]
spell = "fire_wave"          # inferred: wiki max_hit=48        VERIFY
max_hit = 48                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 147, "strength": 147, "defence": 98, "hitpoints": 100, "magic": 98, "ranged": 147}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 146, "mbns": 226, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "Whatever it breathes, I don't want to get in the way of it."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 80      # dragon_attack
block_anim = 89       # dragon_block
death_anim = 92       # dragon_death
death_anim_ticks = 5
attack_sounds = ['synth_3752']
extra_anims = {'dragon_firebreath_all_attack': 81, 'dragon_firebreath_left_attack': 82, 'dragon_firebreath_right_attack': 83, 'dragon_firebreath_middle_attack': 84, 'dragon_firebreath_attack': 86, 'dragon_head_attack': 91, 'dragon_halberd_special_attack': 1203, 'dragon_ranged_attacks': 1990, 'dragon_warhammer_sa_spotanim': 2261, 'dragon_two_handed_sword': 3157, 'dragon_two_handed_sword_blast_spotanim': 3158, 'dragon_block_kbd': 4638, 'dragon_death_elvarg': 4642, 'dragon_claws_spot': 5749, 'dragon_slayer_qip_death1': 6631, 'dragon_slayer_qip_death2': 6632, 'dragon_slayer_qip_death3': 6633, 'dragon_slayer_qip_skel_death': 6634, 'dragon_slayer_qip_magic_door_ready': 6635, 'dragon_slayer_qip_magic_door_open': 6636, 'dragon_slayer_qip_magic_door_closing': 6637, 'dragon_slayer_qip_candle_fire': 6638, 'dragon_slayer_qip_fire': 6645, 'dragon_slayer_qip_fire1x1': 6646, 'dragon_slayer_qip_fire_impact': 6647, 'dragon_slayer_child_death': 6666, 'dragon_slayer_qip_fire1x1_long': 8187, 'dragon_slayer_qip_fire1x1_noloop': 12093}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Corrupted orb' rarity='Varies'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Corrupted spike' rarity='Varies'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Corrupted bowstring' rarity='Varies'
drops = {
    "always": [
        {"obj": "obj.gauntlet_crystal_shard_hm", "count": "30..60"},   # wiki
        # {"obj": None},  # VERIFY unresolved: wiki name 'Weapon frame (corrupted)'
    ],
    "main": {
        "total": 18,
        "entries": [
            {"nothing": True, "weight": 3},   # wiki
            {"obj": "obj.gauntlet_crystal_shard_hm", "weight": 9, "count": "10..21"},   # wiki
            {"obj": "obj.gauntlet_raw_food", "weight": 3, "count": "3..5"},   # wiki
            # {"weight": 2, "count": 1},  # VERIFY unresolved: wiki name 'Grym leaf (corrupted)'
            {"obj": "obj.gauntlet_teleport_crystal_hm", "weight": 1, "count": 1},   # wiki
        ],
    },
}

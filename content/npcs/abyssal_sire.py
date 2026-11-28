# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Abyssal Sire."""
template = "melee"
npc_ids = [5886, 5887, 5888, 5889, 5890, 5891, 5908]
attack_rate = 7                # cache param_14
attack_style = 'melee'        # wiki
# max_hit above is first of wiki "66 (Melee), 96 (with explosion)" (multi-style)   VERIFY
respawn = 1                   # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 180, "strength": 136, "defence": 250, "hitpoints": 425, "magic": 200, "ranged": 1}   # wiki
bonuses = {"attbns": 65, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 40, "dslash": 60, "dcrush": 50, "dmagic": 20, "dlight": 60, "dstandard": 60, "dheavy": 60}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 478.0, "category": 'Bosses, Abyssal Demons', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": 8}   # wiki — poisons the player on hit
xp_bonus = 12.5   # wiki
examine = "{{*}} A higher order of abyssal demon.<br/>{{*}} It's disoriented... for now."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4530    # sire_attack_spawns
block_anim = 4527     # sire_sleeping (idle fallback)
death_anim = 7100     # sire_death
death_anim_ticks = 3
extra_anims = {'sire_attack_miasma': 4531, 'sire_attack_miasma_two': 5367, 'sire_attack_teleport_player': 5368, 'sire_attack_right_whip': 5369, 'sire_attack_double_hook': 5751, 'sire_attack_double_whips': 5755, 'sire_attack_spawns_two': 7095}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.abyssal_ashes"},   # cache param_46 (= wiki)
    ],
    "pre_roll": [
        {"obj": "obj.abyssalsire_unsired", "num": 1, "den": 100},   # wiki
    ],
    "main": {
        "total": 139,
        "entries": [
            {"obj": "obj.cert_battlestaff", "weight": 6, "count": 10, "noted": True},   # wiki
            {"obj": "obj.cert_rune_full_helm", "weight": 4, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_mystic_lava_staff", "weight": 4, "count": 2, "noted": True},   # wiki
            {"obj": "obj.cert_rune_sword", "weight": 4, "count": 3, "noted": True},   # wiki
            {"obj": "obj.cert_rune_platebody", "weight": 4, "count": 2, "noted": True},   # wiki
            {"obj": "obj.cert_rune_kiteshield", "weight": 3, "count": 2, "noted": True},   # wiki
            {"obj": "obj.cert_mystic_air_staff", "weight": 2, "count": 2, "noted": True},   # wiki
            {"obj": "obj.cert_air_battlestaff", "weight": 2, "count": 6, "noted": True},   # wiki
            {"obj": "obj.bloodrune", "weight": 5, "count": "190..210"},   # wiki
            {"obj": "obj.deathrune", "weight": 5, "count": "330..370"},   # wiki
            {"obj": "obj.lawrune", "weight": 5, "count": 250},   # wiki
            {"obj": "obj.soulrune", "weight": 5, "count": "225..275"},   # wiki
            {"obj": "obj.cosmicrune", "weight": 4, "count": 350},   # wiki
            {"obj": "obj.mcannonball", "weight": 4, "count": 300},   # wiki
            {"obj": "obj.cert_earth_orb", "weight": 5, "count": "47..53", "noted": True},   # wiki
            {"obj": "obj.cert_blankrune_high", "weight": 5, "count": 600, "noted": True},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 5, "count": "50..70", "noted": True},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 5, "count": 15, "noted": True},   # wiki
            {"obj": "obj.cert_coal", "weight": 4, "count": "380..420", "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 4, "count": 6, "noted": True},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "weight": 3, "count": 10},   # wiki
            {"obj": "obj.cert_runite_bar", "weight": 2, "count": 5, "noted": True},   # wiki
            {"obj": "obj.cosmic_soul_catalyst", "weight": 2, "count": "220..270"},   # wiki
            {"obj": "obj.coins", "weight": 11, "count": "48000..52000"},   # wiki
            {"obj": "obj.potato_chilli+carne", "weight": 7, "count": 10},   # wiki
            {"obj": "obj.4dose2restore", "weight": 5, "count": 4},   # wiki
            {"obj": "obj.cert_magic_emerald_necklace", "weight": 4, "count": 25, "noted": True},   # wiki
            {"obj": "obj.3dosepotionofsaradomin", "weight": 2, "count": 6},   # wiki
            {"obj": "obj.cert_jug_water", "weight": 2, "count": "250..350", "noted": True},   # wiki
            {"shared": "rareDrop", "weight": 3},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.cert_unidentified_kwuarm", "num": 25, "den": 2224, "count": 25, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_dwarf_weed", "num": 20, "den": 2224, "count": 25, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_cadantine", "num": 20, "den": 2224, "count": 25, "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_lantadyme", "num": 15, "den": 2224, "count": 25, "noted": True},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 180, "clue": "elite"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

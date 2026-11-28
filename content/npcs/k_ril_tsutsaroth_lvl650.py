# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""K'ril Tsutsaroth."""
template = "melee"
npc_ids = [3129]
attack_rate = 6                # cache param_14
attack_style = 'slash, magic'        # wiki
# max_hit above is first of wiki "30 (magic), 46 (melee), 49 (special attack)" (multi-style)   VERIFY
respawn = 150                   # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 30)   # wiki
stats = {"attack": 340, "strength": 300, "defence": 270, "hitpoints": 255, "magic": 200, "ranged": 1}   # wiki
bonuses = {"attbns": 160, "strbns": 31, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 70, "dslash": 80, "dcrush": 80, "dmagic": 80, "dlight": 80, "dstandard": 80, "dheavy": 80}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 350.5, "category": 'Bosses, Greater Demons', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": 16}   # wiki — poisons the player on hit
xp_bonus = 37.5   # wiki
examine = 'A servant of the god Zamorak.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6948    # godwars_zamorak_attack
block_anim = 6947     # godwars_zamorak_defend
death_anim = 6949     # godwars_zamorak_death
death_anim_ticks = 6
attack_sounds = ['synth_3865']
block_sounds = ['synth_3836']
death_sounds = ['synth_3834', 'synth_3859']
extra_anims = {'godwars_zamorak_magic_attack': 6950, 'godwars_zamorak_magic_attack_spotanim': 6951, 'godwars_zamorak_bdygrd_ranged': 7077, 'godwars_zamorak_bdygrd_ranged_proj': 7078, 'godwars_zamorak_magic_attack_spot': 7079, 'godwars_zamorak_magic_attack_proj': 7080}   # db — review for spec use

# drops VERIFY (scraper): main weight rounded: 'Coins' 36.7/127 -> 37
# drops VERIFY (scraper): main weights sum 136 > modal denominator 127; total widened
drops = {
    "always": [
        {"obj": "obj.infernal_ashes"},   # cache param_46 (= wiki)
        {"obj": "obj.nex_frozen_key_zamorak"},   # wiki  VERIFY: cache param_46=infernal_ashes
    ],
    "main": {
        "total": 136,
        "entries": [
            {"obj": "obj.steam_battlestaff", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.zamorak_spear", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_arrow_p++", "weight": 8, "count": "295..300"},   # wiki
            {"obj": "obj.rune_scimitar", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.rune_platelegs", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.dragon_dagger_p++", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.3dose2attack", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.3dose2strength", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.3dose2restore", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.3dosepotionofzamorak", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.coins", "weight": 37, "count": "19500..20000"},   # wiki
            {"obj": "obj.cert_unidentified_lantadyme", "weight": 8, "count": 10, "noted": True},   # wiki
            {"obj": "obj.lantadyme_seed", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.deathrune", "weight": 8, "count": "120..125"},   # wiki
            {"obj": "obj.bloodrune", "weight": 8, "count": "80..85"},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.sotd", "num": 1, "den": 508},   # wiki
            {"obj": "obj.godwars_godsword_hilt_zamorak", "num": 1, "den": 508},   # wiki
            {"obj": "obj.godwars_godsword_blade1", "num": 1, "den": 762},   # wiki
            {"obj": "obj.godwars_godsword_blade2", "num": 1, "den": 762},   # wiki
            {"obj": "obj.godwars_godsword_blade3", "num": 1, "den": 762},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 250, "clue": "elite"},   # wiki
        {"obj": "obj.zamorakpet", "num": 1, "den": 5000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

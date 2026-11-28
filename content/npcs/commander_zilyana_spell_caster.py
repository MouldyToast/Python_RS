# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Commander Zilyana — spell caster."""
template = "spell_caster"
npc_ids = [2205, 6493]
spell = "fire_wave"          # inferred: cb=596        VERIFY
attack_rate = 2                # cache param_14
attack_style = 'crush, magic'        # wiki
# max_hit above is first of wiki "27 (melee), 20 (magic)" (multi-style)   VERIFY
respawn = 150                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 280, "strength": 196, "defence": 300, "hitpoints": 255, "magic": 300, "ranged": 250}   # wiki
bonuses = {"attbns": 195, "strbns": 20, "amagic": 200, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 100, "dslash": 100, "dcrush": 100, "dmagic": 100, "dlight": 100, "dstandard": 100, "dheavy": 75}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 350.0, "category": 'Bosses', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 37.5   # wiki
examine = "Commander of Saradomin's forces."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6967    # godwars_saradomin_attack
block_anim = 6969     # godwars_saradomin_defend
death_anim = 6968     # godwars_saradomin_death
death_anim_ticks = 5
block_sounds = ['synth_3886']
extra_anims = {'godwars_saradomin_magic_attack': 6970, 'godwars_saradomin_magic_attack_spotanim': 6971, 'godwars_saradomin_sword_attack_spot': 7003, 'godwars_saradomin_light_attk_spot': 7075, 'godwars_saradomin_magic_attack_spotanim_short': 9958}   # db — review for spec use

# drops VERIFY (scraper): main weight rounded: 'Coins' 31.2/127 -> 31
# drops VERIFY (scraper): main weights sum 133 > modal denominator 127; total widened
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.nex_frozen_key_saradomin"},   # wiki
    ],
    "main": {
        "total": 133,
        "entries": [
            {"obj": "obj.saradomin_sword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.rune_dart", "weight": 8, "count": "35..40"},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.rune_plateskirt", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.4doseprayerrestore", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.3dosepotionofsaradomin", "weight": 6, "count": 3},   # wiki
            {"obj": "obj.4dose2restore", "weight": 6, "count": 3},   # wiki
            {"obj": "obj.3dose2defense", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.3dose1magic", "weight": 8, "count": 3},   # wiki
            {"obj": "obj.coins", "weight": 31, "count": "19500..20000"},   # wiki
            {"obj": "obj.cert_diamond", "weight": 8, "count": 6, "noted": True},   # wiki
            {"obj": "obj.lawrune", "weight": 8, "count": "95..100"},   # wiki
            {"obj": "obj.cert_unidentified_ranarr", "weight": 8, "count": 5, "noted": True},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 8, "count": 2},   # wiki
            {"obj": "obj.magic_tree_seed", "weight": 1, "count": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.saradomin_light", "num": 1, "den": 254},   # wiki
            {"obj": "obj.acb", "num": 1, "den": 508},   # wiki
            {"obj": "obj.godwars_godsword_hilt_saradomin", "num": 1, "den": 508},   # wiki
            {"obj": "obj.godwars_godsword_blade1", "num": 1, "den": 762},   # wiki
            {"obj": "obj.godwars_godsword_blade2", "num": 1, "den": 762},   # wiki
            {"obj": "obj.godwars_godsword_blade3", "num": 1, "den": 762},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 250, "clue": "elite"},   # wiki
        {"obj": "obj.saradominpet", "num": 1, "den": 5000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

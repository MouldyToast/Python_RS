# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Tormented Demon — spell caster."""
template = "spell_caster"
npc_ids = [13599, 13600, 13601, 13602]
spell = "fire_wave"          # inferred: cb=450        VERIFY
attack_rate = 6                # cache param_14
attack_style = 'all'        # wiki
respawn = 21                   # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 30)   # wiki
stats = {"attack": 255, "strength": 255, "defence": 150, "hitpoints": 600, "magic": 255, "ranged": 255}   # wiki
bonuses = {"attbns": 400, "strbns": 10, "amagic": 300, "mbns": 5, "arange": 300, "rngbns": 5, "dstab": 75, "dslash": 175, "dcrush": 68, "dmagic": 5, "dlight": 140, "dstandard": 150, "dheavy": 90}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 1065.0, "category": 'Greater Demons', "masters": ['chaeldar', 'nieve', 'kuradal']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
xp_bonus = 77.5   # wiki
examine = 'Lucien must be incredibly powerful if he can bind such demons to his will.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 11392   # luc2_undead_demon_melee
block_anim = 11393    # luc2_undead_demon_defend
death_anim = 11394    # luc2_undead_demon_death
death_anim_ticks = 5
attack_sounds = ['synth_9264', 'synth_9263']
block_sounds = ['synth_9234', 'synth_9262', 'synth_9247', 'synth_9248', 'synth_9214', 'synth_9255', 'synth_9220', 'synth_9231']
death_sounds = ['synth_9230', 'synth_9246']
extra_anims = {'luc2_undead_demon_explosion_fire': 11387, 'luc2_undead_demon_swipe_spot': 11398, 'luc2_undead_demon_shield_spot': 11399, 'luc2_undead_demon_explosion_fire_spot': 11400, 'luc2_undead_demon_shield_restore_spot': 11401, 'luc2_undead_demon_summon_spotanim': 11402, 'luc2_undead_demon_death_spot': 11403, 'luc2_undead_demon_summon_spotanim_prototype': 11404, 'luc2_undead_demon_fireball_large_proj': 11405}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.infernal_ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 51,
        "entries": [
            {"obj": "obj.dragon_dagger", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.cert_battlestaff", "weight": 3, "count": 1, "noted": True},   # wiki
            {"obj": "obj.rune_platebody", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.chaosrune", "weight": 4, "count": "25..100"},   # wiki
            {"obj": "obj.soulrune", "weight": 2, "count": "50..75"},   # wiki
            {"obj": "obj.rune_arrow", "weight": 4, "count": "65..125"},   # wiki
            {"obj": "obj.mantaray", "weight": 4, "count": "1..2"},   # wiki
            {"obj": "obj.4doseprayerrestore", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.2doseprayerrestore", "weight": 1, "count": 2},   # wiki
            {"obj": "obj.malicious_ashes", "weight": 2, "count": "2..3"},   # wiki
            {"obj": "obj.cert_fire_orb", "weight": 2, "count": "5..7", "noted": True},   # wiki
            {"obj": "obj.dragon_arrowheads", "weight": 1, "count": "30..40"},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.bone_claw", "num": 499, "den": 250000},   # wiki
            {"obj": "obj.tormented_synapse", "num": 1, "den": 500},   # wiki
            {"obj": "obj.unidentified_kwuarm", "num": 10, "den": 408},   # wiki
            {"obj": "obj.unidentified_dwarf_weed", "num": 8, "den": 408},   # wiki
            {"obj": "obj.unidentified_cadantine", "num": 8, "den": 408},   # wiki
            {"obj": "obj.unidentified_lantadyme", "num": 6, "den": 408},   # wiki
            {"obj": "obj.unidentified_avantoe", "num": 5, "den": 408},   # wiki
            {"obj": "obj.unidentified_ranarr", "num": 4, "den": 408},   # wiki
            {"obj": "obj.unidentified_snapdragon", "num": 4, "den": 408},   # wiki
            {"obj": "obj.unidentified_torstol", "num": 3, "den": 408},   # wiki
            {"obj": "obj.smouldering_gland", "num": 1, "den": 25},   # wiki
            {"obj": "obj.smouldering_pile_of_flesh", "num": 1, "den": 25},   # wiki
            {"obj": "obj.smouldering_heart", "num": 1, "den": 125},   # wiki
            {"obj": "obj.teleportscroll_guthixian_temple", "num": 1, "den": 12, "count": 2},   # wiki
            {"obj": "obj.cert_unstrung_magic_shortbow", "num": 29, "den": 255, "noted": True},   # wiki
            {"obj": "obj.unstrung_magic_longbow", "num": 1, "den": 255},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 128, "clue": "elite"},   # wiki
    ],
}

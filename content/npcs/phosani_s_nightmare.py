# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Phosani's Nightmare — spell caster."""
template = "spell_caster"
npc_ids = [9416, 9417, 9418, 9419, 9420, 9421, 9422, 11153, 11154, 11155]
spell = "fire_wave"          # inferred: cb=1024        VERIFY
attack_rate = 6                # cache param_14
attack_style = 'slash, ranged, magic'        # wiki
# max_hit above is first of wiki "73 (melee), 80 (magic/ranged), ~85 (dash)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 150, "strength": 150, "defence": 150, "hitpoints": 3200, "magic": 150, "ranged": 150}   # wiki
bonuses = {"attbns": 220, "strbns": 274, "amagic": 220, "mbns": 162, "arange": 220, "rngbns": 162, "dstab": 120, "dslash": 180, "dcrush": 40, "dmagic": 600, "dlight": 600, "dstandard": 600, "dheavy": 600}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Sweet dreams are most definitely not made of this.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8598    # nightmare_attack_rift
block_anim = 8593     # nightmare_idle (idle fallback)
death_anim = 8612     # nightmare_death
death_anim_ticks = 9
extra_anims = {'nightmare_staff_special': 8532, 'nightmare_parasite_attack_ranged': 8554, 'nightmare_parasite_attack_magic': 8555, 'nightmare_parasite_vomit_spotanim': 8558, 'nightmare_parasite_death': 8559, 'nightmare_parasite_spawn': 8560, 'nightmare_sanctuary_death_loop': 8582, 'nightmare_attack_melee': 8594, 'nightmare_attack_magic': 8595, 'nightmare_attack_ranged': 8596, 'nightmare_attack_surge': 8597, 'nightmare_attack_confusion': 8599, 'nightmare_attack_infection': 8600, 'nightmare_attack_segment': 8601, 'nightmare_attack_summon': 8602, 'nightmare_attack_charge': 8603, 'nightmare_attack_blast': 8604, 'nightmare_attack_trance': 8605, 'nightmare_attack_parasite': 8606, 'nightmare_attack_blast_despawn': 8608, 'nightmare_attack_blast_respawn': 8610, 'nightmare_spawn_initial': 8611, 'nightmare_projectile_ranged': 8614, 'nightmare_separate_spotanim_petals_inactive_initial': 8616, 'nightmare_separate_spotanim_petals_inactive_spawn': 8617, 'nightmare_separate_spotanim_petals_inactive_idle': 8618, 'nightmare_separate_spotanim_petals_active_spawn': 8619, 'nightmare_separate_spotanim_petals_active_idle': 8620, 'nightmare_separate_spotanim_petals_active_despawn': 8621, 'nightmare_separate_spotanim_berry_inactive_initial': 8622, 'nightmare_separate_spotanim_berry_inactive_spawn': 8623, 'nightmare_separate_spotanim_berry_inactive_idle': 8624, 'nightmare_separate_spotanim_berry_active_spawn': 8625, 'nightmare_separate_spotanim_berry_active_idle': 8626, 'nightmare_separate_spotanim_berry_active_despawn': 8627, 'nightmare_infection_spotanim_initial': 8629, 'nightmare_infection_spotanim_spawn': 8630, 'nightmare_infection_spotanim_idle': 8631, 'nightmare_infection_spotanim_despawn': 8632, 'nightmare_impact_blast_spotanim': 8633, 'nightmare_attack_rift_fast': 8971, 'nightmare_attack_rift_phase_04_start': 9102, 'nightmare_attack_rift_phase_04_idle': 9103, 'nightmare_attack_rift_phase_04_finish': 9104, 'nightmare_parasite_attack_ranged_merge': 9807}   # db — review for spec use

# drops VERIFY (scraper): main weights sum 101 > modal denominator 100; total widened
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # wiki
    ],
    "main": {
        "total": 101,
        "entries": [
            {"obj": "obj.cosmicrune", "weight": 4, "count": "247..420"},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": "165..305"},   # wiki
            {"obj": "obj.deathrune", "weight": 4, "count": "165..305"},   # wiki
            {"obj": "obj.bloodrune", "weight": 4, "count": "343..765"},   # wiki
            {"obj": "obj.soulrune", "weight": 4, "count": "110..228"},   # wiki
            {"obj": "obj.mcannonball", "weight": 4, "count": "137..382"},   # wiki
            {"obj": "obj.rune_arrow", "weight": 3, "count": "412..957"},   # wiki
            {"obj": "obj.cert_mithril_ore", "weight": 5, "count": "165..305", "noted": True},   # wiki
            {"obj": "obj.cert_coal", "weight": 4, "count": "220..458", "noted": True},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 4, "count": "165..305", "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 4, "count": "40..95", "noted": True},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 4, "count": "40..95", "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_cadantine", "weight": 4, "count": "13..26", "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_torstol", "weight": 4, "count": "13..26", "noted": True},   # wiki
            {"obj": "obj.snapdragon_seed", "weight": 3, "count": "5..10"},   # wiki
            {"obj": "obj.cert_uncut_emerald", "weight": 3, "count": "33..75", "noted": True},   # wiki
            {"obj": "obj.cert_uncut_ruby", "weight": 3, "count": "27..60", "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 2, "count": "11..26", "noted": True},   # wiki
            {"obj": "obj.bass", "weight": 6, "count": "16..29"},   # wiki
            {"obj": "obj.shark", "weight": 6, "count": "13..26"},   # wiki
            {"obj": "obj.3doseprayerrestore", "weight": 5, "count": "8..15"},   # wiki
            {"obj": "obj.sanfew_salve_3_dose", "weight": 5, "count": "6..12"},   # wiki
            {"obj": "obj.3dosepotionofsaradomin", "weight": 5, "count": "8..15"},   # wiki
            {"obj": "obj.3dosepotionofzamorak", "weight": 5, "count": "8..15"},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": "41417..74500"},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.nightmare_staff", "num": 69, "den": 35000},   # wiki
            {"obj": "obj.inquisitors_helm", "num": 1, "den": 700},   # wiki
            {"obj": "obj.inquisitors_body", "num": 1, "den": 700},   # wiki
            {"obj": "obj.inquisitors_skirt", "num": 1, "den": 700},   # wiki
            {"obj": "obj.inquisitors_mace", "num": 31, "den": 35000},   # wiki
            {"obj": "obj.eldritch_orb", "num": 1, "den": 1600},   # wiki
            {"obj": "obj.harmonised_orb", "num": 1, "den": 1600},   # wiki
            {"obj": "obj.volatile_orb", "num": 1, "den": 1600},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 35, "clue": "elite"},   # wiki
        {"obj": "obj.slepe_teleport_consumable", "num": 1, "den": 25},   # wiki
        {"obj": "obj.nightmare_challenge_morph", "num": 1, "den": 200},   # wiki
        {"obj": "obj.nightmarepet", "num": 1, "den": 1400},   # wiki
        {"obj": "obj.jar_of_dreams", "num": 1, "den": 4000},   # wiki
    ],
}

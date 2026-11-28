# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""The Nightmare — spell caster."""
template = "spell_caster"
npc_ids = [9425, 9426, 9427, 9428, 9429, 9430, 9431]
spell = "fire_wave"          # inferred: cb=814        VERIFY
attack_rate = 6                # cache param_14
attack_style = 'slash, ranged, magic'        # wiki
# max_hit above is first of wiki "50/60 (Melee), 33/39 (Ranged and Magic), Increased by 20% if using incorrect protection prayer" (multi-style)   VERIFY
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 150, "strength": 150, "defence": 150, "hitpoints": 2400, "magic": 150, "ranged": 150}   # wiki
bonuses = {"attbns": 140, "strbns": 128, "amagic": 140, "mbns": 64, "arange": 140, "rngbns": 64, "dstab": 120, "dslash": 180, "dcrush": 40, "dmagic": 600, "dlight": 600, "dstandard": 600, "dheavy": 600}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Sweet dreams are most definitely not made of this.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8598    # nightmare_attack_rift
block_anim = 8593     # nightmare_idle (idle fallback)
death_anim = 8612     # nightmare_death
death_anim_ticks = 9
extra_anims = {'nightmare_staff_special': 8532, 'nightmare_parasite_attack_ranged': 8554, 'nightmare_parasite_attack_magic': 8555, 'nightmare_parasite_vomit_spotanim': 8558, 'nightmare_parasite_death': 8559, 'nightmare_parasite_spawn': 8560, 'nightmare_sanctuary_death_loop': 8582, 'nightmare_attack_melee': 8594, 'nightmare_attack_magic': 8595, 'nightmare_attack_ranged': 8596, 'nightmare_attack_surge': 8597, 'nightmare_attack_confusion': 8599, 'nightmare_attack_infection': 8600, 'nightmare_attack_segment': 8601, 'nightmare_attack_summon': 8602, 'nightmare_attack_charge': 8603, 'nightmare_attack_blast': 8604, 'nightmare_attack_trance': 8605, 'nightmare_attack_parasite': 8606, 'nightmare_attack_blast_despawn': 8608, 'nightmare_attack_blast_respawn': 8610, 'nightmare_spawn_initial': 8611, 'nightmare_projectile_ranged': 8614, 'nightmare_separate_spotanim_petals_inactive_initial': 8616, 'nightmare_separate_spotanim_petals_inactive_spawn': 8617, 'nightmare_separate_spotanim_petals_inactive_idle': 8618, 'nightmare_separate_spotanim_petals_active_spawn': 8619, 'nightmare_separate_spotanim_petals_active_idle': 8620, 'nightmare_separate_spotanim_petals_active_despawn': 8621, 'nightmare_separate_spotanim_berry_inactive_initial': 8622, 'nightmare_separate_spotanim_berry_inactive_spawn': 8623, 'nightmare_separate_spotanim_berry_inactive_idle': 8624, 'nightmare_separate_spotanim_berry_active_spawn': 8625, 'nightmare_separate_spotanim_berry_active_idle': 8626, 'nightmare_separate_spotanim_berry_active_despawn': 8627, 'nightmare_infection_spotanim_initial': 8629, 'nightmare_infection_spotanim_spawn': 8630, 'nightmare_infection_spotanim_idle': 8631, 'nightmare_infection_spotanim_despawn': 8632, 'nightmare_impact_blast_spotanim': 8633, 'nightmare_attack_rift_fast': 8971, 'nightmare_attack_rift_phase_04_start': 9102, 'nightmare_attack_rift_phase_04_idle': 9103, 'nightmare_attack_rift_phase_04_finish': 9104, 'nightmare_parasite_attack_ranged_merge': 9807}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # wiki
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 100,
        "entries": [
            {"obj": "obj.cosmicrune", "weight": 4, "count": "11..242"},   # wiki
            {"obj": "obj.naturerune", "weight": 4, "count": "8..176"},   # wiki
            {"obj": "obj.deathrune", "weight": 4, "count": "7..176"},   # wiki
            {"obj": "obj.bloodrune", "weight": 4, "count": "16..440"},   # wiki
            {"obj": "obj.soulrune", "weight": 4, "count": "8..132"},   # wiki
            {"obj": "obj.mcannonball", "weight": 4, "count": "6..220"},   # wiki
            {"obj": "obj.rune_arrow", "weight": 3, "count": "31..547"},   # wiki
            {"obj": "obj.cert_mithril_ore", "weight": 4, "count": "11..176", "noted": True},   # wiki
            {"obj": "obj.cert_coal", "weight": 4, "count": "15..264", "noted": True},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 4, "count": "9..176", "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_ore", "weight": 4, "count": "40..95", "noted": True},   # wiki
            {"obj": "obj.cert_magic_logs", "weight": 4, "count": "1..55", "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_cadantine", "weight": 4, "count": "1..16", "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_torstol", "weight": 4, "count": "1..16", "noted": True},   # wiki
            {"obj": "obj.snapdragon_seed", "weight": 3, "count": "1..7"},   # wiki
            {"obj": "obj.cert_uncut_emerald", "weight": 3, "count": "2..44", "noted": True},   # wiki
            {"obj": "obj.cert_uncut_ruby", "weight": 3, "count": "27..60", "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 2, "count": "1..16", "noted": True},   # wiki
            {"obj": "obj.bass", "weight": 6, "count": "1..18"},   # wiki
            {"obj": "obj.shark", "weight": 6, "count": "1..16"},   # wiki
            {"obj": "obj.3doseprayerrestore", "weight": 5, "count": "1..10"},   # wiki
            {"obj": "obj.sanfew_salve_3_dose", "weight": 5, "count": "1..8"},   # wiki
            {"obj": "obj.3dosepotionofsaradomin", "weight": 5, "count": "1..10"},   # wiki
            {"obj": "obj.3dosepotionofzamorak", "weight": 5, "count": "1..10"},   # wiki
            {"obj": "obj.coins", "weight": 2, "count": "2291..43958"},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.nightmare_staff", "num": 1, "den": 300},   # wiki
            {"obj": "obj.inquisitors_helm", "num": 1, "den": 420},   # wiki
            {"obj": "obj.inquisitors_body", "num": 1, "den": 420},   # wiki
            {"obj": "obj.inquisitors_skirt", "num": 1, "den": 420},   # wiki
            {"obj": "obj.inquisitors_mace", "num": 1, "den": 750},   # wiki
            {"obj": "obj.eldritch_orb", "num": 1, "den": 960},   # wiki
            {"obj": "obj.harmonised_orb", "num": 1, "den": 960},   # wiki
            {"obj": "obj.volatile_orb", "num": 1, "den": 960},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 190, "clue": "elite"},   # wiki
        {"obj": "obj.nightmarepet", "num": 1, "den": 800},   # wiki
        {"obj": "obj.jar_of_dreams", "num": 1, "den": 1900},   # wiki
    ],
}

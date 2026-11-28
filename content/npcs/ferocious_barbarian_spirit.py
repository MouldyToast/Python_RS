# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ferocious barbarian spirit."""
template = "melee"
npc_ids = [5566]
max_hit = 18                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 10)   # wiki
stats = {"attack": 150, "strength": 140, "defence": 100, "hitpoints": 190, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 9, "strbns": 15, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 73, "dcrush": 72, "dmagic": -3, "dlight": 72, "dstandard": 30, "dheavy": 72}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 5.0   # wiki
examine = 'He looks a tad upset.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6726    # brut_angry_spirit_attack
block_anim = 6728     # brut_angry_spirit_defend
death_anim = 6727     # brut_angry_spirit_death
death_anim_ticks = 6

# drops VERIFY (scraper): shared herb: unparseable access rate ''
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Reward casket (elite)' (conditional — see wiki raritynotes)
drops = {
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.mithril_mace", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.adamant_mace", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_mace", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.brut_mithril_spear", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_knife", "weight": 4, "count": 20},   # wiki
            {"obj": "obj.adamant_dart_p", "weight": 4, "count": 20},   # wiki
            {"obj": "obj.rune_arrow", "weight": 4, "count": 10},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite", "weight": 4, "count": 10},   # wiki
            {"obj": "obj.deathrune", "weight": 8, "count": "5..9"},   # wiki
            {"obj": "obj.ranarr_seed", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.brutal_1doseprayerrestore", "weight": 16, "count": 1},   # wiki
            {"obj": "obj.brutal_2doseprayerrestore", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.brutal_1dose2strength", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.brutal_2dose2strength", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.brutal_1dose2attack", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.brutal_2dose2attack", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.brutal_1dose2defense", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.brutal_2dose2defense", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.brutal_1dose1antidragon", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.brutal_2dose1antidragon", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.brutal_2dose2antipoison", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.brutal_2dosefisherspotion", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.yew_logs", "weight": 2, "count": 3},   # wiki
            {"obj": "obj.cert_steel_bar", "weight": 2, "count": 2, "noted": True},   # wiki
            {"obj": "obj.cert_mithril_bar", "weight": 2, "count": 2, "noted": True},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 1, "count": 1, "noted": True},   # wiki
            {"obj": "obj.cert_runite_bar", "weight": 1, "count": 1, "noted": True},   # wiki
            {"obj": "obj.cert_big_bones", "weight": 7, "count": 10, "noted": True},   # wiki
            {"obj": "obj.shark", "weight": 6, "count": 3},   # wiki
            {"shared": "herb", "weight": 10, "count": "1..2"},   # wiki
            {"shared": "gem", "weight": 8},   # wiki
        ],
    },
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Elite Black Knight."""
template = "melee"
npc_ids = [13463, 13464]
max_hit = 13                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 90, "strength": 120, "defence": 90, "hitpoints": 90, "magic": 70, "ranged": 20}   # wiki
bonuses = {"attbns": 85, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 110, "dslash": 130, "dcrush": 40, "dmagic": -5, "dlight": 140, "dstandard": 135, "dheavy": 60}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
xp_bonus = 7.5   # wiki
examine = 'A Black Knight with lots of combat experience.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7045    # dh_sword_update_slash
block_anim = 7055     # dh_sword_update_block
extra_anims = {'dh_sword_update_saradomin_special_spotanim': 7050, 'dh_sword_update_zamorak_special_spotanim': 7051, 'dh_sword_update_smash': 7054, 'dh_sword_update_defend': 7056, 'dh_sword_update_armadyl_special_spotanim': 7062, 'dh_sword_update_saradomin_god_special_spotanim': 7063, 'dh_sword_update_bandos_special_spotanim': 7064, 'dh_sword_update_dragon_spotanim': 7065, 'dh_sword_update_dragon_special_player': 7066}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Elite black full helm' rarity='Varies'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Elite black platebody' rarity='Varies'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Elite black platelegs' rarity='Varies'
# drops VERIFY (scraper): clue (hard): unparseable rarity 'Rare'
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 122,
        "entries": [
            {"obj": "obj.cert_opal_necklace", "weight": 7, "count": "3..5", "noted": True},   # wiki
            {"obj": "obj.cert_sapphire_necklace", "weight": 7, "count": "6..10", "noted": True},   # wiki
            {"obj": "obj.cert_emerald_ring", "weight": 7, "count": "6..10", "noted": True},   # wiki
            {"obj": "obj.cert_jade_ring", "weight": 4, "count": "1..3", "noted": True},   # wiki
            {"obj": "obj.cert_jade_necklace", "weight": 4, "count": "2..5", "noted": True},   # wiki
            {"obj": "obj.cert_ruby", "weight": 3, "count": "3..5", "noted": True},   # wiki
            {"obj": "obj.cert_sapphire", "weight": 3, "count": "8..12", "noted": True},   # wiki
            {"obj": "obj.cert_emerald", "weight": 3, "count": "5..8", "noted": True},   # wiki
            {"obj": "obj.cert_ruby_ring", "weight": 3, "count": "3..5", "noted": True},   # wiki
            {"obj": "obj.cert_diamond_ring", "weight": 3, "count": "2..5", "noted": True},   # wiki
            {"obj": "obj.cert_unstrung_topaz_amulet", "weight": 2, "count": "2..3", "noted": True},   # wiki
            {"obj": "obj.dragonstone", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragonstone_ring", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.1doseprayerrestore", "weight": 14, "count": "1..3"},   # wiki
            {"obj": "obj.fish_pie", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.meat_pie", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.3dose1magic", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.1doserangerspotion", "weight": 3, "count": "1..2"},   # wiki
            {"obj": "obj.2dose2strength", "weight": 3, "count": "1..2"},   # wiki
            {"obj": "obj.2dose2attack", "weight": 3, "count": "1..2"},   # wiki
            {"obj": "obj.lobster", "weight": 2, "count": "2..4"},   # wiki
            {"obj": "obj.cooked_chompy", "weight": 1, "count": 28},   # wiki
            {"obj": "obj.coins", "weight": 19, "count": "545..2500"},   # wiki
            {"obj": "obj.xbows_bolt_tips_sapphire", "weight": 4, "count": "45..60"},   # wiki
            {"obj": "obj.opal_bolttips", "weight": 4, "count": "30..40"},   # wiki
            {"obj": "obj.xbows_bolt_tips_emerald", "weight": 4, "count": "30..45"},   # wiki
            {"obj": "obj.cert_silver_bar", "weight": 3, "count": "20..30", "noted": True},   # wiki
            {"obj": "obj.xbows_bolt_tips_dragonstone", "weight": 2, "count": "25..75"},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "weight": 1, "count": "15..60"},   # wiki
        ],
    },
}

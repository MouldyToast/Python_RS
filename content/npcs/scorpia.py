# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Scorpia."""
template = "melee"
npc_ids = [6615]
max_hit = 16                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 14                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 35)   # wiki
stats = {"attack": 250, "strength": 150, "defence": 180, "hitpoints": 200, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 60, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 246, "dslash": 284, "dcrush": 284, "dmagic": 44, "dlight": 284, "dstandard": 284, "dheavy": 284}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 260.0, "category": 'Bosses, Scorpions', "masters": ['turael', 'spria', 'krystilia', 'mazchna', 'konar', 'nieve', 'duradel']}   # wiki
poisonous = {"damage": 20}   # wiki — poisons the player on hit
xp_bonus = 30.0   # wiki
examine = 'Queen of the Scorpions.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6254    # scorpion_update_attack_tail
block_anim = 6255     # scorpion_update_defend
death_anim = 6256     # scorpion_update_death
death_anim_ticks = 5

drops = {
    "pre_roll": [
        {"obj": "obj.odium_shard3", "num": 1, "den": 256},   # wiki
        {"obj": "obj.malediction_shard3", "num": 1, "den": 256},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.cert_battlestaff", "weight": 6, "count": "5..8", "noted": True},   # wiki
            {"obj": "obj.rune_2h_sword", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.rune_pickaxe", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.rune_kiteshield", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_platelegs", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_scimitar", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_warhammer", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.mystic_earth_staff", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.mystic_robe_top", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.mystic_robe_bottom", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_scimitar", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_2h_sword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.deathrune", "weight": 8, "count": "100..150"},   # wiki
            {"obj": "obj.bloodrune", "weight": 8, "count": "100..150"},   # wiki
            {"obj": "obj.chaosrune", "weight": 8, "count": "150..200"},   # wiki
            {"obj": "obj.cert_unidentified_kwuarm", "weight": 5, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_dwarf_weed", "weight": 5, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_torstol", "weight": 5, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_unidentified_snapdragon", "weight": 5, "count": "4..7", "noted": True},   # wiki
            {"obj": "obj.cert_uncut_ruby", "weight": 6, "count": "15..20", "noted": True},   # wiki
            {"obj": "obj.cert_uncut_diamond", "weight": 4, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_runite_ore", "weight": 4, "count": 3, "noted": True},   # wiki
            {"obj": "obj.dragon_javelin_head", "weight": 4, "count": "30..50"},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "weight": 2, "count": "6..10"},   # wiki
            {"obj": "obj.coins", "weight": 7, "count": "25002..34962"},   # wiki
            {"obj": "obj.cert_blighted_anglerfish", "weight": 5, "count": "15..25", "noted": True},   # wiki
            {"obj": "obj.cert_blighted_4dose2restore", "weight": 5, "count": 5, "noted": True},   # wiki
            {"obj": "obj.tablet_wildycrabs", "weight": 2, "count": 2},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.looting_bag", "num": 1, "den": 3, "condition": "wilderness"},   # wiki
        {"obj": "obj.arceuus_corpse_scorpion", "num": 1, "den": 18},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 100, "clue": "hard"},   # wiki
        {"obj": "obj.scorpia_pet", "num": 4, "den": 8063},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

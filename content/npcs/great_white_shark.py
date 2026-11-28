# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Great white shark."""
template = "melee"
npc_ids = [15200]
max_hit = 15                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 155, "strength": 145, "defence": 70, "hitpoints": 243, "magic": 0, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 15, "dlight": 100, "dstandard": 20, "dheavy": 40}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Jaws with such strength they can rip apart metal cages.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13199   # sailing_shark_attack01
block_anim = 13198    # sailing_shark_idle01 (idle fallback)
death_anim = 13200    # sailing_shark_death01
attack_sounds = ['synth_10884', 'synth_10882', 'synth_10883']
death_sounds = ['synth_10875', 'synth_10874']
extra_anims = {'sailing_shark_death_loop01': 13204}   # db — review for spec use

drops = {
    "pre_roll": [
        {"obj": "obj.broken_dragon_hook", "num": 1, "den": 500},   # wiki
        {"obj": "obj.sailing_boat_large_keel_part_dragon", "num": 1, "den": 500},   # wiki
        {"obj": "obj.sailing_boat_keel_part_dragon", "num": 1, "den": 1000},   # wiki
        {"obj": "obj.dragon_sheet", "num": 1, "den": 200, "count": "1..2"},   # wiki
    ],
    "main": {
        "total": 100,
        "entries": [
            {"obj": "obj.rune_cannonball", "weight": 4, "count": "24..36"},   # wiki
            {"obj": "obj.dragon_cannonball", "weight": 2, "count": "12..18"},   # wiki
            {"obj": "obj.sailing_fremennik_shipwreck_salvage", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.battlestaff", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_sword", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.mystic_hat", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.black_dhide_shield", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.dragon_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.dragon_longsword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.raw_shark", "weight": 17, "count": 1},   # wiki
            {"obj": "obj.strung_diamond_amulet", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": "15000..20000"},   # wiki
            {"obj": "obj.rune_arrow", "weight": 8, "count": "50..65"},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite", "weight": 8, "count": "30..50"},   # wiki
            {"obj": "obj.xbows_bolt_tips_onyx", "weight": 4, "count": "4..6"},   # wiki
            {"obj": "obj.dragon_dart_tip", "weight": 3, "count": "15..25"},   # wiki
            {"obj": "obj.crystal_key", "weight": 2, "count": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_great_white_shark_jaw", "num": 1, "den": 2},   # wiki
        {"obj": "obj.sailing_great_white_shark_liver", "num": 1, "den": 10},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 200, "clue": "elite"},   # wiki
    ],
}

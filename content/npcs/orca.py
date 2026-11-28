# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Orca."""
template = "melee"
npc_ids = [15204]
max_hit = 13                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'slash'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 165, "strength": 125, "defence": 75, "hitpoints": 370, "magic": 1, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 150, "dstandard": 60, "dheavy": 40}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'A real killer of a whale (though arguably, not a whale at all).'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13210   # sailing_orca_attack01
block_anim = 13209    # sailing_orca_idle01 (idle fallback)
death_anim = 13212    # sailing_orca_death_loop01
extra_anims = {'sailing_orca_attack02': 13211, 'sailing_orca_death01': 13213}   # db — review for spec use

# drops VERIFY (scraper): pre_roll row skipped, unparseable rarity: 'Dragon nails' rarity='Unknown'
# drops VERIFY (scraper): pre_roll row skipped, unparseable rarity: 'Dragon metal sheet' rarity='Unknown'
# drops VERIFY (scraper): pre_roll row skipped, unparseable rarity: 'Dragon keel parts' rarity='Unknown'
# drops VERIFY (scraper): pre_roll row skipped, unparseable rarity: 'Large dragon keel parts' rarity='Unknown'
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # wiki
    ],
    "pre_roll": [
        {"obj": "obj.echo_pearl", "num": 1, "den": 70},   # wiki
    ],
    "main": {
        "total": 92,
        "entries": [
            {"obj": "obj.rune_arrow", "weight": 10, "count": "50..75"},   # wiki
            {"obj": "obj.rune_cannonball", "weight": 5, "count": "24..42"},   # wiki
            {"obj": "obj.bloodrune", "weight": 3, "count": "45..70"},   # wiki
            {"obj": "obj.dragon_cannonball", "weight": 2, "count": "18..24"},   # wiki
            {"obj": "obj.rune_longsword", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.rune_platelegs", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.rune_warhammer", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.coral_pillar_frag", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.coral_umbral_frag", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": "15000..20000"},   # wiki
            {"obj": "obj.raw_seaturtle", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.bigoysterpearls", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.boat_repair_kit_camphor", "weight": 6, "count": "1..2"},   # wiki
            {"obj": "obj.sailing_fremennik_shipwreck_salvage", "weight": 6, "count": 1},   # wiki
            {"shared": "gem", "weight": 2},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.flax_seed", "num": 5, "den": 460},   # wiki
            {"obj": "obj.hemp_seed", "num": 3, "den": 460},   # wiki
            {"obj": "obj.cotton_seed", "num": 2, "den": 460},   # wiki
            {"obj": "obj.camphor_seed", "num": 15, "den": 1840},   # wiki
            {"obj": "obj.ironwood_seed", "num": 4, "den": 1840},   # wiki
            {"obj": "obj.rosewood_seed", "num": 1, "den": 1840},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_orca_blubber", "num": 1, "den": 2},   # wiki
        {"obj": "obj.sailing_orca_teeth", "num": 1, "den": 10},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 130, "clue": "elite"},   # wiki
    ],
}

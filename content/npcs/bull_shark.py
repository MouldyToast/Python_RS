# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bull shark."""
template = "melee"
npc_ids = [15194]
max_hit = 5                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'slash'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 80, "strength": 45, "defence": 20, "hitpoints": 81, "magic": 1, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 100, "dstandard": 20, "dheavy": 40}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'A predator of the sea.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13199   # sailing_shark_attack01
block_anim = 13198    # sailing_shark_idle01 (idle fallback)
death_anim = 13200    # sailing_shark_death01
attack_sounds = ['synth_10884', 'synth_10882', 'synth_10883']
death_sounds = ['synth_10875', 'synth_10874']
extra_anims = {'sailing_shark_death_loop01': 13204}   # db — review for spec use

drops = {
    "main": {
        "total": 100,
        "entries": [
            {"obj": "obj.xbows_crossbow_adamantite", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.adamant_platelegs", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.adamant_mace", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.adamant_halberd", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.snakeskin_chaps", "weight": 5, "count": 1},   # wiki
            {"obj": "obj.battlestaff", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.water_battlestaff", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.rune_dagger", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 12, "count": "3000..8000"},   # wiki
            {"obj": "obj.emerald_ring", "weight": 12, "count": 1},   # wiki
            {"obj": "obj.mithril_arrowheads", "weight": 10, "count": "20..40"},   # wiki
            {"obj": "obj.raw_shark", "weight": 8, "count": 1},   # wiki
            {"obj": "obj.deathrune", "weight": 5, "count": "20..30"},   # wiki
            {"obj": "obj.mcannonball", "weight": 4, "count": "48..60"},   # wiki
            {"obj": "obj.sailing_fisherman_shipwreck_salvage", "weight": 2, "count": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.coral_elkhorn_frag", "num": 12, "den": 1000},   # wiki
            {"obj": "obj.coral_pillar_frag", "num": 6, "den": 1000},   # wiki
            {"obj": "obj.coral_umbral_frag", "num": 2, "den": 1000},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_bull_shark_jaw", "num": 1, "den": 3},   # wiki
        {"obj": "obj.sailing_bull_shark_liver", "num": 1, "den": 10},   # wiki
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 100, "clue": "medium"},   # wiki
    ],
}

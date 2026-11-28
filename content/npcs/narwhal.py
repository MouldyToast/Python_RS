# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Narwhal."""
template = "melee"
npc_ids = [15202]
max_hit = 7                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'slash'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 95, "strength": 65, "defence": 50, "hitpoints": 187, "magic": 1, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 20, "dlight": 65, "dstandard": 65, "dheavy": 40}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'Currently swimming in the ocean.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13202   # sailing_monodon_attack01
block_anim = 13201    # sailing_monodon_idle01 (idle fallback)
death_anim = 13205    # sailing_monodon_death01
attack_sounds = ['synth_10805']
death_sounds = ['synth_10875', 'synth_10874']
extra_anims = {'sailing_monodon_attack02': 13203, 'sailing_monodon_death_loop01': 13206}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.big_bones"},   # wiki
    ],
    "pre_roll": [
        {"obj": "obj.narwhal_horn", "num": 1, "den": 20},   # wiki
        {"obj": "obj.nails_dragon", "num": 1, "den": 75, "count": "3..7"},   # wiki
    ],
    "main": {
        "total": 60,
        "entries": [
            {"obj": "obj.rune_mace", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_scimitar", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_sword", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.waterrune", "weight": 15, "count": "300..800"},   # wiki
            {"obj": "obj.adamant_arrow", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.rune_arrow", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.adamant_cannonball", "weight": 4, "count": "36..54"},   # wiki
            {"obj": "obj.rune_cannonball", "weight": 2, "count": "30..42"},   # wiki
            {"obj": "obj.swamppaste", "weight": 8, "count": "40..60"},   # wiki
            {"obj": "obj.cert_giant_seaweed", "weight": 6, "count": 1, "noted": True},   # wiki
            {"obj": "obj.casket", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.old_boot", "weight": 1, "count": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.flax_seed", "num": 5, "den": 75, "count": "2..3"},   # wiki
            {"obj": "obj.hemp_seed", "num": 3, "den": 75, "count": "2..3"},   # wiki
            {"obj": "obj.cotton_seed", "num": 2, "den": 75, "count": "2..3"},   # wiki
            {"obj": "obj.coral_elkhorn_frag", "num": 6, "den": 200, "count": "1..2"},   # wiki
            {"obj": "obj.coral_pillar_frag", "num": 3, "den": 200, "count": "1..2"},   # wiki
            {"obj": "obj.coral_umbral_frag", "num": 1, "den": 200, "count": "1..2"},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_narwhal_blubber", "num": 1, "den": 2},   # wiki
        {"obj": "obj.sailing_narwhal_tusk", "num": 1, "den": 10},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 150, "clue": "hard"},   # wiki
    ],
}

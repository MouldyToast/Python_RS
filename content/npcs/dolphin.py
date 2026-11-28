# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dolphin."""
template = "melee"
npc_ids = [15234]
max_hit = 2                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'slash'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 25, "strength": 10, "defence": 0, "hitpoints": 45, "magic": 1, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 15, "dstandard": 15, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'A bottlenose dolphin.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13221   # sailing_dolphin_attack01
block_anim = 13220    # sailing_dolphin_idle01 (idle fallback)
death_anim = 13223    # sailing_dolphin_death01
extra_anims = {'sailing_dolphin_attack02': 13222, 'sailing_dolphin_death_loop01': 13224}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "pre_roll": [
        {"obj": "obj.echo_pearl", "num": 1, "den": 1200},   # wiki
    ],
    "main": {
        "total": 50,
        "entries": [
            {"obj": "obj.waterrune", "weight": 15, "count": "50..80"},   # wiki
            {"obj": "obj.iron_cannonball", "weight": 8, "count": "30..42"},   # wiki
            {"obj": "obj.bronze_cannonball", "weight": 6, "count": "36..54"},   # wiki
            {"obj": "obj.cert_seaweed", "weight": 10, "count": "3..5", "noted": True},   # wiki
            {"obj": "obj.flax_seed", "weight": 4, "count": "3..5"},   # wiki
            {"obj": "obj.swamppaste", "weight": 4, "count": "40..60"},   # wiki
            {"obj": "obj.coral_elkhorn_frag", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.casket", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.ball_gnomeball_game", "weight": 1, "count": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_easy_simple001", "num": 1, "den": 55, "clue": "easy"},   # wiki
    ],
}

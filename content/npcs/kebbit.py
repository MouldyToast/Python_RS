# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Kebbit."""
template = "melee"
npc_ids = [1494]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 50, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100}   # wiki
examine = 'A little bigger than usual...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5304    # uber_kebbit_attack
block_anim = 5305     # uber_kebbit_defend
death_anim = 5303     # uber_kebbit_death
death_anim_ticks = 5
extra_anims = {'uber_kebbit_ready_spotanim': 5294}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.eaglepeak_crystal_feather2"},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Chompy bird."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [1475]
max_hit = 0                    # wiki
attack_rate = 4                # default
attack_style = 'none'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 5, "strength": 5, "defence": 3, "hitpoints": 10, "magic": 0, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 10.0, "category": 'Birds', "masters": ['turael', 'spria']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A large boisterous bird, a delicacy for ogres.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6761    # chompy_update_attack
block_anim = 6763     # chompy_update_defend
death_anim = 6762     # chompy_update_death
death_anim_ticks = 2

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.raw_chompy"},   # wiki
        {"obj": "obj.feather", "count": "10..30"},   # wiki
    ],
    "main": {
        "total": 500,
        "entries": [
            {"obj": "obj.chompybird_pet", "weight": 1, "count": 1},   # wiki
        ],
    },
}

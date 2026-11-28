# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Tar Monster."""
# classification: wiki attack_style override ('typeless ranged')
template = "ranged"
npc_ids = [7804]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 9                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'typeless ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 120, "strength": 80, "defence": 70, "hitpoints": 200, "magic": 1, "ranged": 100}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
examine = 'Icky sticky flicky.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7678    # fossil_npc_lavabeast_attack
block_anim = 7679     # fossil_npc_lavabeast_defend
extra_anims = {'fossil_npc_lavabeast_spawn': 7675}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "main": {
        "total": 3,
        "entries": [
            {"obj": "obj.swamp_tar", "weight": 1, "count": 10},   # wiki
        ],
    },
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bruise Blamish Snail."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [2652]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 3                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'ranged'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 25)   # wiki
stats = {"attack": 0, "strength": 0, "defence": 27, "hitpoints": 15, "magic": 1, "ranged": 20}   # wiki
bonuses = {"attbns": 10, "strbns": 10, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 5, "dslash": 5, "dcrush": 30, "dmagic": 5, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A bruise blue coloured blamish snail, these types are said to spit acid.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1277    # snail_attack
block_anim = 1278     # snail_defend
death_anim = 1279     # snail_death
death_anim_ticks = 3

drops = {
    "always": [
        # {"obj": None},  # VERIFY unresolved: wiki name 'Blamish blue shell (pointed)'
        {"obj": "obj.snail_corpse3"},   # wiki
    ],
}

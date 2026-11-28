# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Bark Blamish Snail."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [2648]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 2                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'ranged'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 30)   # wiki
stats = {"attack": 0, "strength": 0, "defence": 20, "hitpoints": 22, "magic": 1, "ranged": 10}   # wiki
bonuses = {"attbns": 10, "strbns": 10, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 5, "dslash": 5, "dcrush": 30, "dmagic": 5, "dlight": 30, "dstandard": 30, "dheavy": 30}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A branch bark coloured blamish snail, these types are said to spit acid.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1277    # snail_attack
block_anim = 1278     # snail_defend
death_anim = 1279     # snail_death
death_anim_ticks = 3

drops = {
    "always": [
        {"obj": "obj.shellround_orange"},   # wiki
        {"obj": "obj.snail_corpse2"},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Thing under the bed."""
template = "melee"
npc_ids = [2115]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'melee'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 5, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = "It's just like that dream I use{{sic}} to have when I was little!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2167    # wom_bed_attack
block_anim = 2168     # wom_bed_block
death_anim = 2169     # wom_bed_death
death_anim_ticks = 4

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}

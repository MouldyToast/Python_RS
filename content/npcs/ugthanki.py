# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ugthanki."""
template = "melee"
npc_ids = [4652]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 350                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 35, "strength": 35, "defence": 35, "hitpoints": 45, "magic": 0, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A vicious attacking camel.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 49      # camel_attack
block_anim = 50       # camel_block
death_anim = 52       # camel_death
death_anim_ticks = 1

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
        {"obj": "obj.raw_ugthanki_meat"},   # wiki
    ],
}

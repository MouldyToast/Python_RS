# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Mounted terrorbird gnome."""
# classification: wiki attack_style override ('stab')
template = "melee"
npc_ids = [2068, 5971, 5972, 5973]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 30                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 40, "strength": 40, "defence": 40, "hitpoints": 55, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 2, "dstab": 16, "dslash": 16, "dcrush": 18, "dmagic": 15, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 55.0, "category": 'Birds', "masters": ['turael', 'spria']}   # wiki
examine = 'These gnomes know how to get around!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6790    # mounted_terrorbird_attack
block_anim = 6792     # mounted_terrorbird_defend
death_anim = 6791     # mounted_terrorbird_death
death_anim_ticks = 7

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}

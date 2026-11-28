# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Penguin."""
template = "melee"
npc_ids = [2063]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 30                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 25)   # wiki
stats = {"attack": 1, "strength": 2, "defence": 2, "hitpoints": 4, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 4.0, "category": 'Birds', "masters": ['turael', 'spria']}   # wiki
examine = 'An inhabitant of icy regions.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5669    # peng_gentoo_attack
block_anim = 5670     # peng_gentoo_defend
death_anim = 5671     # peng_gentoo_death
death_anim_ticks = 4

drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Gnome guard."""
template = "melee"
npc_ids = [6081]
max_hit = 3                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'slash'        # wiki
respawn = 30                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 17, "strength": 17, "defence": 17, "hitpoints": 31, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 8, "strbns": 13, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A tree gnome guard.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 12043   # gnome_attackbow
block_anim = 12046    # gnome_block
death_anim = 12048    # gnome_death
death_anim_ticks = 1
extra_anims = {'gnome_throw': 201, 'gnome_staff_block': 3964, 'gnome_staff_attack': 3966, 'gnome_staff_death': 3967, 'gnome_mage_attack': 3968, 'gnome_unarmed_attack': 3969, 'gnome_attackunarmed': 12044, 'gnome_attacksword': 12045}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}

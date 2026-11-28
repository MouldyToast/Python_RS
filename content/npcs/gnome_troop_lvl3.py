# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Gnome troop."""
template = "ranged"
npc_ids = [5966, 5967]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 1                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'ranged'        # wiki
respawn = 30                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 3, "magic": 1, "ranged": 5}   # wiki
bonuses = {"attbns": 2, "strbns": 3, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 2, "dstab": 3, "dslash": 4, "dcrush": 5, "dmagic": 2, "dlight": 4, "dstandard": 4, "dheavy": 4}   # wiki (cache params win at runtime until file-first refactor)
examine = "It's a tree gnome trooper."   # wiki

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

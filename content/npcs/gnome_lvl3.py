# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Gnome."""
template = "ranged"
npc_ids = [5968, 5970]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush, ranged'        # wiki
respawn = 60                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 3, "magic": 1, "ranged": 5}   # wiki
bonuses = {"attbns": -42, "strbns": -42, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 2, "dstab": -42, "dslash": -42, "dcrush": -42, "dmagic": -42, "dlight": -42, "dstandard": -42, "dheavy": -42}   # wiki (cache params win at runtime until file-first refactor)
examine = 'Like a mini man!'   # wiki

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
    "tertiary": [
        {"obj": "obj.trail_clue_medium_sextant001", "num": 1, "den": 150, "clue": "medium"},   # wiki
    ],
}

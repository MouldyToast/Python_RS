# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Gnome Mage — spell caster."""
template = "spell_caster"
npc_ids = [6099]
spell = "wind_strike"          # inferred: wiki max_hit=1        VERIFY
max_hit = 1                    # wiki
attack_rate = 6                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 3, "strength": 1, "defence": 1, "hitpoints": 10, "magic": 1, "ranged": 5}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -30, "dslash": -30, "dcrush": -30, "dmagic": -30, "dlight": -30, "dstandard": -30, "dheavy": -30}   # wiki (cache params win at runtime until file-first refactor)
examine = 'A battle mage of the gnomish variety.'   # wiki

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

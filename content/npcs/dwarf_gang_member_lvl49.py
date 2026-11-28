# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dwarf gang member."""
template = "melee"
npc_ids = [1356]
max_hit = 7                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'crush'        # wiki
respawn = 25                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 30, "strength": 60, "defence": 57, "hitpoints": 25, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 7, "dslash": 7, "dcrush": 0, "dmagic": 0, "dlight": 7, "dstandard": 7, "dheavy": 7}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 25.0, "category": 'Dwarves', "masters": ['turael', 'spria']}   # wiki
examine = 'A short stout menacing fellow.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 99      # dwarf_attack
block_anim = 100      # dwarf_block
death_anim = 102      # dwarf_death
death_anim_ticks = 1
extra_anims = {'dwarf_stone_throw_launch': 922, 'dwarf_crossbow_attack': 7863}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Guard."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [5185, 5186, 5187, 5188, 5189]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 100                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 8, "strength": 6, "defence": 9, "hitpoints": 16, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 5, "strbns": 7, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 3, "dslash": 4, "dcrush": 4, "dmagic": 2, "dlight": 3, "dstandard": 3, "dheavy": 3}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 16.0, "category": 'Dwarves', "masters": ['turael', 'spria']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False}   # wiki
examine = 'A dwarven guard.'   # wiki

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

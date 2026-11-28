# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Goat."""
template = "melee"
npc_ids = [1792, 1793, 1795, 1796]
max_hit = 4                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 20, "strength": 20, "defence": 20, "hitpoints": 21, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 10, "strbns": 29, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 10, "dslash": 10, "dcrush": 0, "dmagic": 0, "dlight": 10, "dstandard": 10, "dheavy": 10}   # wiki (cache params win at runtime until file-first refactor)
examine = "They'll eat anything!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 250     # sheep_attack
block_anim = 251      # sheep_block
death_anim = 253      # sheep_death
death_anim_ticks = 1
extra_anims = {'sheep_update_death': 5336, 'sheep_update_defend': 5337, 'sheep_update_attack': 5338, 'sheep_update_shaggy_defend': 5346}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
        {"obj": "obj.desert_goat_horn"},   # wiki  VERIFY: cache param_46=bones
    ],
}

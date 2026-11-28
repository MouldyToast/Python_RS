# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ice demon."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [7585]
attack_rate = 3                # cache param_14
attack_style = 'ranged, magic'        # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("fire", 150)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 240, "hitpoints": 210, "magic": 585, "ranged": 585}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 70, "dslash": 70, "dcrush": 110, "dmagic": 40, "dlight": 140, "dstandard": 140, "dheavy": 140}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 7.5   # wiki
examine = 'Lord of the Icefiends.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 64      # demon_attack
block_anim = 65       # demon_block
death_anim = 67       # demon_death
death_anim_ticks = 6
extra_anims = {'demon_death_greater': 68, 'demon_spawn_fly': 1539, 'demon_spawn_attack': 1540, 'demon_spawn_death': 1541, 'demon_spawn_parry': 1542, 'demon_spawn_spotanim': 1543, 'demon_update_fireball_spotanim': 4631, 'demon_attack_greater': 4644, 'demon_update_defend': 4676, 'demon_update_death': 4677, 'demon_update_attack': 4678, 'demon_update_attack_greater': 4679, 'demon_update_attack_lesser': 4680}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.fiendish_ashes"},   # cache param_46 (= wiki)
        {"obj": "obj.raids_stinkhorn_mushroom", "count": 7},   # wiki  VERIFY: cache param_46=fiendish_ashes
        {"obj": "obj.raids_endarkened_juice", "count": 7},   # wiki  VERIFY: cache param_46=fiendish_ashes
        {"obj": "obj.raids_cicely", "count": 5},   # wiki  VERIFY: cache param_46=fiendish_ashes
    ],
}

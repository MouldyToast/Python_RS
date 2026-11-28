# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Jungle Demon."""
template = "melee"
npc_ids = [1443, 6382]
max_hit = 32                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'slash, magic'        # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("fire", 25)   # wiki
stats = {"attack": 170, "strength": 170, "defence": 170, "hitpoints": 170, "magic": 170, "ranged": 1}   # wiki
bonuses = {"attbns": 50, "strbns": 50, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 50, "dcrush": 0, "dmagic": 50, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 7.5   # wiki
examine = 'A Greater Jungle Demon. A magical aura emanates from its hide.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 64      # demon_attack
block_anim = 65       # demon_block
death_anim = 67       # demon_death
death_anim_ticks = 6
extra_anims = {'demon_death_greater': 68, 'demon_spawn_fly': 1539, 'demon_spawn_attack': 1540, 'demon_spawn_death': 1541, 'demon_spawn_parry': 1542, 'demon_spawn_spotanim': 1543, 'demon_update_fireball_spotanim': 4631, 'demon_attack_greater': 4644, 'demon_update_defend': 4676, 'demon_update_death': 4677, 'demon_update_attack': 4678, 'demon_update_attack_greater': 4679, 'demon_update_attack_lesser': 4680}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.malicious_ashes"},   # cache param_46 (= wiki)
    ],
}

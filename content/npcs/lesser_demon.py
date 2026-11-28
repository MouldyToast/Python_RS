# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Lesser demon."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [12365]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 12                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 40)   # wiki
stats = {"attack": 110, "strength": 110, "defence": 110, "hitpoints": 80, "magic": 110, "ranged": 110}   # wiki
bonuses = {"attbns": 100, "strbns": 0, "amagic": 100, "mbns": 0, "arange": 100, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Lesser Demons', "masters": ['krystilia', 'vannaka', 'chaeldar']}   # wiki
examine = 'Lesser, but still pretty big.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 64      # demon_attack
block_anim = 65       # demon_block
death_anim = 67       # demon_death
death_anim_ticks = 6
extra_anims = {'demon_death_greater': 68, 'demon_spawn_fly': 1539, 'demon_spawn_attack': 1540, 'demon_spawn_death': 1541, 'demon_spawn_parry': 1542, 'demon_spawn_spotanim': 1543, 'demon_update_fireball_spotanim': 4631, 'demon_attack_greater': 4644, 'demon_update_defend': 4676, 'demon_update_death': 4677, 'demon_update_attack': 4678, 'demon_update_attack_greater': 4679, 'demon_update_attack_lesser': 4680}   # db — review for spec use

# drops VERIFY (scraper): main row 'Lesser demon champion scroll' restricted to dropversion 'Level 82' (kept, review)
drops = {
    "main": {
        "total": 5000,
        "entries": [
            {"obj": "obj.champions_challenge_lesserdemon", "weight": 1, "count": 1},   # wiki  VERIFY dropversion 'Level 82' only
        ],
    },
}

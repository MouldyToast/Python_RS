# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Death spawn."""
template = "melee"
npc_ids = [10]
max_hit = 2                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'typeless slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 67, "strength": 7, "defence": 30, "hitpoints": 60, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 20, "dcrush": 20, "dmagic": 0, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
examine = 'An evil death spawn.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 1540    # demon_spawn_attack
block_anim = 1542     # demon_spawn_parry
death_anim = 1541     # demon_spawn_death
death_anim_ticks = 1
extra_anims = {'demon_spawn_spotanim': 1543}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.fiendish_ashes"},   # cache param_46 (= wiki)
    ],
}

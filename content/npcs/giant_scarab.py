# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Giant Scarab."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [797, 6343]
max_hit = 20                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab, ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 50)   # wiki
stats = {"attack": 169, "strength": 190, "defence": 169, "hitpoints": 130, "magic": 1, "ranged": 190}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 70, "dslash": 99, "dcrush": 99, "dmagic": 159, "dlight": 149, "dstandard": 103, "dheavy": 149}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 137.0, "category": 'Scabarites', "masters": ['nieve']}   # wiki
poisonous = {"damage": 9}   # wiki — poisons the player on hit
xp_bonus = 5.0   # wiki
examine = 'A huge scarab.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5457    # contact_boss_attack
block_anim = 5458     # contact_boss_defend
death_anim = 5456     # contact_boss_death
death_anim_ticks = 2
extra_anims = {'contact_boss_spawn': 5452, 'contact_boss_spawn_rev': 5453, 'contact_boss_spawn_quick': 9800, 'contact_boss_death_and_rev': 9801, 'contact_boss_death_no_delay': 9802}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.contact_keris"},   # wiki
    ],
}

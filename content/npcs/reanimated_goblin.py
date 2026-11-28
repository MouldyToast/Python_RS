# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Reanimated goblin."""
template = "melee"
npc_ids = [7018]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'melee'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 5, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": -21, "strbns": -15, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -15, "dslash": -15, "dcrush": -15, "dmagic": -15, "dlight": -15, "dstandard": -15, "dheavy": -15}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 5.0, "category": 'Goblins', "masters": ['turael', 'spria']}   # wiki
examine = 'This creature has been dragged back from the grave.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 310     # goblin_attack_armed
block_anim = 312      # goblin_block
death_anim = 313      # goblin_death
death_anim_ticks = 1
extra_anims = {'goblin_attack_unarmed': 309, 'goblin_ready_spear': 1737, 'goblin_walk_spear': 1738, 'goblin_update_casting_spotanim': 6133}   # db — review for spec use

drops = {
    "tertiary": [
        {"obj": "obj.champions_challenge_goblin", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.rag_goblin_bone", "num": 1, "den": 4},   # wiki
    ],
}

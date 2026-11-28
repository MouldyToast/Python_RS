# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Rabbit."""
template = "melee"
npc_ids = [9118]
max_hit = 40                    # wiki
attack_rate = 3                # wiki attack_speed
attack_style = 'typeless crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 600, "strength": 200, "defence": 450, "hitpoints": 2000, "magic": 300, "ranged": 1}   # wiki
bonuses = {"attbns": 80, "strbns": 60, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 150, "dslash": 150, "dcrush": 150, "dmagic": 150, "dlight": 200, "dstandard": 200, "dheavy": 200}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 112.5   # wiki
examine = 'A cute bunny rabbit.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6090    # rabbit_update_attack
block_anim = 6091     # rabbit_update_defend
death_anim = 6092     # rabbit_update_death
death_anim_ticks = 3
extra_anims = {'rabbit_update_walk_projanim': 6093}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.prif_crystal_grail"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.rag_rabbit_bone", "num": 1, "den": 4},   # wiki
    ],
}

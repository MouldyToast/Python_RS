# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Crypt rat."""
template = "melee"
npc_ids = [1679]
max_hit = 3                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 70, "strength": 20, "defence": 20, "hitpoints": 35, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 35.0, "category": 'Rats', "masters": ['turael', 'spria']}   # wiki
examine = 'A nasty little rodent.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 240     # rat_attack
block_anim = 241      # rat_block
death_anim = 243      # rat_death
death_anim_ticks = 1
extra_anims = {'rat_pier_death': 2894}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "tertiary": [
        {"obj": "obj.rag_rat_bone", "num": 1, "den": 4},   # wiki
    ],
}

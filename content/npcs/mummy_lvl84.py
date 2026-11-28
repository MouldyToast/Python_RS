# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Mummy."""
template = "melee"
npc_ids = [949, 950, 951, 952, 953, 7658, 7659, 7660, 7661, 7662]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
respawn = 10                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 90, "strength": 30, "defence": 90, "hitpoints": 90, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 30, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 90, "dslash": 90, "dcrush": 30, "dmagic": 90, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = 'This mummy looks like it means business!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5554    # mummy_update_sword_attack
block_anim = 5556     # mummy_update_defend
death_anim = 5555     # mummy_update_death
death_anim_ticks = 5
extra_anims = {'mummy_update_civillian_attack': 5549, 'mummy_update_civillian_defend': 5550, 'mummy_update_sword_walk': 5553}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
}

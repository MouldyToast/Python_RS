# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Treus Dayth."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [3616]
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged, crush'        # wiki
# max_hit above is first of wiki "15 (Ranged), 8 (Crush)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = ("wind", 25)   # wiki
stats = {"attack": 70, "strength": 70, "defence": 100, "hitpoints": 100, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 5, "dslash": 5, "dcrush": 5, "dmagic": -5, "dlight": 5, "dstandard": 5, "dheavy": 5}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 100.0, "category": 'Ghosts', "masters": ['turael', 'spria', 'mazchna']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100}   # wiki
examine = 'Eeek! A big ghost!'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5540    # ghost_update_tendrill_attack
block_anim = 5541     # ghost_update_tendrill_defend
death_anim = 5542     # ghost_update_tendrill_death
death_anim_ticks = 6
extra_anims = {'ghost_update_tendrill_attack_merge': 10119, 'ghost_update_tendrill_attack_thrall': 11101, 'ghost_update_tendrill_death_thrall': 11595, 'ghost_update_tendrill_defend_thrall': 11744}   # db — review for spec use

drops = {
    "tertiary": [
        {"obj": "obj.trail_clue_beginner", "num": 1, "den": 90, "clue": "beginner"},   # wiki
    ],
}

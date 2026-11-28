# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Angry tortugan."""
# classification: wiki attack_style override ('stab')
template = "melee"
npc_ids = [15170]
max_hit = 7                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'stab'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 90, "strength": 65, "defence": 50, "hitpoints": 75, "magic": 40, "ranged": 1}   # wiki
bonuses = {"attbns": 20, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 80, "dslash": 80, "dcrush": 50, "dmagic": 30, "dlight": 80, "dstandard": 80, "dheavy": 80}   # wiki (cache params win at runtime until file-first refactor)
xp_bonus = 5.0   # wiki
examine = 'Mad, and its tortally your fault.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 12596   # tortugan_staff_stab
block_anim = 12592    # tortugan_ready_staff (idle fallback)
death_anim = 12597    # tortugan_death
death_anim_ticks = 3
attack_sounds = ['synth_10889']
death_sounds = ['synth_10887', 'synth_10888', 'synth_10886', 'synth_10885']

drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
    ],
}

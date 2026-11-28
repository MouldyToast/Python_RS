# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Spawn."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [5916]
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged, crush'        # wiki
# max_hit above is first of wiki "9 Ranged, 4 Melee" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 120, "strength": 30, "defence": 10, "hitpoints": 15, "magic": 1, "ranged": 50}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": -10, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A juvenile spawn.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 4522    # abyssal_spawn_attack
block_anim = 4523     # abyssal_spawn_defend
death_anim = 4521     # abyssal_spawn_death
death_anim_ticks = 1
extra_anims = {'abyssal_spawn_projanim': 4526}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.fiendish_ashes"},   # cache param_46 (= wiki)
    ],
}

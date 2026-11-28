# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Scion."""
template = "ranged"
npc_ids = [5918]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 4                # wiki attack_speed
attack_style = 'ranged, crush'        # wiki
# max_hit above is first of wiki "16 (Ranged), 10 (Melee)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 120, "strength": 90, "defence": 50, "hitpoints": 50, "magic": 1, "ranged": 100}   # wiki
bonuses = {"attbns": 30, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 30, "rngbns": 30, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": -10, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A mature spawn.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7126    # abyssal_scion_attack_melee
block_anim = 7128     # abyssal_scion_defend
death_anim = 7129     # abyssal_scion_death
death_anim_ticks = 2
extra_anims = {'abyssal_scion_spawn': 7123, 'abyssal_scion_attack_ranged': 7127}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.fiendish_ashes"},   # cache param_46 (= wiki)
    ],
}

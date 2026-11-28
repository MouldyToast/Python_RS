# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Wyrmling."""
# classification: wiki attack_style override ('slash')
template = "melee"
npc_ids = [13031, 13032]
max_hit = 5                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 20, "strength": 30, "defence": 40, "hitpoints": 65, "magic": 60, "ranged": 15}   # wiki
bonuses = {"attbns": 0, "strbns": 10, "amagic": 0, "mbns": 10, "arange": 0, "rngbns": 0, "dstab": 20, "dslash": 50, "dcrush": 50, "dmagic": 50, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 65.0, "category": 'Wyrms', "masters": ['chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
examine = "Don't let it wyrm its way in."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8270    # wyrm_attack_melee
block_anim = 8266     # wyrm_walk (idle fallback)
death_anim = 8272     # wyrm_death
death_anim_ticks = 4
attack_sounds = ['synth_4085']
extra_anims = {'wyrm_attack_magic': 8271}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.babywyrm_bones"},   # cache param_46 (= wiki)
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

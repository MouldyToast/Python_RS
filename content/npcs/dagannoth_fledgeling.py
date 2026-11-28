# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Dagannoth fledgeling."""
template = "melee"
npc_ids = [2264]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 30                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 35)   # wiki
stats = {"attack": 50, "strength": 50, "defence": 50, "hitpoints": 100, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 0.0, "category": 'Dagannoth', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
xp_bonus = -100.0   # wiki
examine = 'A knee-high horror from the ocean depths...'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2776    # slayer_lizard_attack
block_anim = 2777     # slayer_lizard_defend
death_anim = 2778     # slayer_lizard_death
death_anim_ticks = 1

drops = {
    "always": [
        {"obj": "obj.bones"},   # cache param_46 (= wiki)
    ],
    "tertiary": [
        {"obj": "obj.rag_dagganoth_bone", "num": 1, "den": 4},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

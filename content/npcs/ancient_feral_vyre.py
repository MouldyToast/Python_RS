# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ancient feral vyre."""
template = "melee"
npc_ids = [15760, 16229, 16230, 16231, 16232]
max_hit = 10                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'slash'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 144, "strength": 88, "defence": 88, "hitpoints": 81, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 20, "dcrush": 20, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
examine = "I've a feeling we're not in Morytania anymore."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 14185   # feyal_vyre_attack
block_anim = 14186    # feyal_vyre_defend
death_anim = 14187    # feyal_vyre_death
death_anim_ticks = 1

drops = {
    "always": [
        {"obj": "obj.vampire_dust"},   # cache param_46 (= wiki)
    ],
}

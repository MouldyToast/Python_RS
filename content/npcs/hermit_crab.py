# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Hermit crab."""
template = "melee"
npc_ids = [14852]
max_hit = 1                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'crush'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 75, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": -50, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
examine = 'Why so crabby?'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 12532   # hermit_crab_attack
block_anim = 12530    # hermit_crab_ready (idle fallback)
death_anim = 12533    # hermit_crab_death
death_anim_ticks = 2

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Sandy paint' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): clue (easy): unparseable rarity 'Unknown'
drops = {
    "main": {
        "total": 128,
        "entries": [
            {"nothing": True, "weight": 13},   # wiki
            {"obj": "obj.coins", "weight": 29, "count": 4},   # wiki
            {"obj": "obj.coins", "weight": 18, "count": 8},   # wiki
            {"obj": "obj.coins", "weight": 8, "count": 36},   # wiki
            {"obj": "obj.big_net", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.casket", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.coconut_shell", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.edible_seaweed", "weight": 2, "count": 2},   # wiki
            {"obj": "obj.oysterempty", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.fishing_bait", "weight": 2, "count": 10},   # wiki
            {"obj": "obj.fishing_rod", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.giant_seaweed", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.iron_cannonball", "weight": 6, "count": "5..9"},   # wiki
            {"obj": "obj.iron_claws", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.opal_bolttips", "weight": 2, "count": 5},   # wiki
            {"obj": "obj.raw_anchovies", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.raw_herring", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.raw_sardine", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.raw_shrimp", "weight": 6, "count": 1},   # wiki
            {"obj": "obj.seaweed", "weight": 2, "count": 1},   # wiki
            {"obj": "obj.seaweed_seed", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.net", "weight": 5, "count": 1},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.coral_elkhorn_frag", "num": 6, "den": 1280},   # wiki
            {"obj": "obj.coral_pillar_frag", "num": 3, "den": 1280},   # wiki
            {"obj": "obj.coral_umbral_frag", "num": 1, "den": 1280},   # wiki
        ],
    },
}

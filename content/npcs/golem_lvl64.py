# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Golem."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [9051]
max_hit = 0                    # wiki
attack_rate = 4                # default
attack_style = 'none'        # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 1, "strength": 1, "defence": 1, "hitpoints": 14, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A golem made of tephra.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 7923    # ds2_stone_guardian_attack
block_anim = 7925     # ds2_stone_guardian_defend
death_anim = 7924     # ds2_stone_guardian_death
death_anim_ticks = 5
extra_anims = {'ds2_stone_guardian_melee': 7927, 'ds2_stone_guardian_attack_move': 8410}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.zalcano_imbued_ore", "count": "16..24"},   # wiki
    ],
}

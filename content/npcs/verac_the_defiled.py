# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Verac the Defiled."""
template = "melee"
npc_ids = [1677]
attack_rate = 5                # cache param_14
attack_style = 'stab'        # wiki
# max_hit above is first of wiki "23 (Stab), 15 (Protect from Melee)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 50)   # wiki
stats = {"attack": 100, "strength": 100, "defence": 100, "hitpoints": 100, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 72, "amagic": -42, "mbns": 0, "arange": -14, "rngbns": 0, "dstab": 227, "dslash": 230, "dcrush": 221, "dmagic": 0, "dlight": 225, "dstandard": 225, "dheavy": 225}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 112.5, "category": 'Bosses', "masters": ['konar', 'nieve', 'duradel', 'kuradal']}   # wiki
xp_bonus = 12.5   # wiki
examine = 'A vengeful spirit corrupted by dark magic.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 2062    # barrow_guthan_crush
block_anim = 2063     # barrow_guthan_defend

drops = {
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

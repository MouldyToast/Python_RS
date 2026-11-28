# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""The Jormungand."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [9291]
max_hit = 22                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic, melee'        # wiki
# max_hit above is first of wiki "22, 50+ (Gaze attack), 50+ (Bind attack)" (multi-style)   VERIFY
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("earth", 40)   # wiki
stats = {"attack": 214, "strength": 214, "defence": 214, "hitpoints": 600, "magic": 214, "ranged": 214}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 50, "dslash": 50, "dcrush": 10, "dmagic": 50, "dlight": 50, "dstandard": 50, "dheavy": 50}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 600.0, "category": 'Basilisks', "masters": ['vannaka', 'chaeldar']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 5.0   # wiki
examine = 'The serpent king.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8510    # jormungand_melee
block_anim = 8509     # jormungand_ready (idle fallback)
death_anim = 8516     # jormungand_death_part_1
death_anim_ticks = 3
extra_anims = {'jormungand_magic': 8511, 'jormungand_death_part_2': 8517}   # db — review for spec use

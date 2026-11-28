# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Thermonuclear smoke devil."""
# classification: wiki attack_style override ('ranged')
template = "ranged"
npc_ids = [13659]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
max_hit = 32                    # wiki
attack_rate = 2                # cache param_14
attack_style = 'ranged'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 20)   # wiki
stats = {"attack": 230, "strength": 220, "defence": 150, "hitpoints": 500, "magic": 1, "ranged": 310}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 12, "dcrush": 20, "dmagic": 200, "dlight": 300, "dstandard": 300, "dheavy": 300}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"category": 'Bosses, Smoke Devils', "masters": ['konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'Woah.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 3847    # lore_dust_devil_attack
block_anim = 3848     # lore_dust_devil_defend
death_anim = 3849     # lore_dust_devil_death
death_anim_ticks = 5
extra_anims = {'lore_dust_devil_npc_cloud_spotanim': 3857, 'lore_dust_devil_attack_special_01': 11854, 'lore_dust_devil_attack_special_02': 11855}   # db — review for spec use

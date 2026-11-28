# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Xarpus."""
# classification: wiki attack_style override ('typeless ranged, poison')
template = "ranged"
npc_ids = [10772]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 4                # cache param_14
attack_style = 'typeless ranged, poison'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 50)   # wiki
stats = {"attack": 1, "strength": 1, "defence": 200, "hitpoints": 6000, "magic": 220, "ranged": 100}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 160, "dstandard": 160, "dheavy": 160}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
examine = 'King of the yarasa.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 8059    # tob_xarpus_attack_ranged
block_anim = 8058     # tob_xarpus_idle (idle fallback)
death_anim = 8062     # tob_xarpus_death_a
death_anim_ticks = 1
attack_sounds = ['synth_3290']
death_sounds = ['synth_4014']
extra_anims = {'tob_xarpus_death_b': 8063}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.tob_book_xarpus"},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Skogre."""
template = "melee"
npc_ids = [872, 878, 879]
max_hit = 5                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush'        # wiki
respawn = 50                   # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 20, "strength": 36, "defence": 35, "hitpoints": 71, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 71.0, "category": 'Ogres, Skeletons', "masters": ['turael', 'spria', 'vannaka']}   # wiki
examine = "It's falling apart!"   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 359     # ogre_attack
block_anim = 360      # ogre_block
death_anim = 361      # ogre_death
death_anim_ticks = 3
extra_anims = {'ogre_fake_death': 2090, 'ogre_breath': 2101}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.zogre_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.zogre_coffinkey"},   # wiki  VERIFY: cache param_46=zogre_bones
    ],
    "tertiary": [
        {"obj": "obj.champions_challenge_skeleton", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
        {"obj": "obj.rag_zogre_bone", "num": 1, "den": 4},   # wiki
    ],
}

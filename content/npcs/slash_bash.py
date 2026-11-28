# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Slash Bash."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [882]
max_hit = 13                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'ranged, crush'        # wiki
aggressive = True             # wiki
attributes = ['undead']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 100, "strength": 120, "defence": 60, "hitpoints": 100, "magic": 1, "ranged": 100}   # wiki
bonuses = {"attbns": 22, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 30, "dslash": 30, "dcrush": 30, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 100.0, "category": 'Zombies', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = 'A powerful looking Zogre.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 359     # ogre_attack
block_anim = 360      # ogre_block
death_anim = 361      # ogre_death
death_anim_ticks = 3
extra_anims = {'ogre_fake_death': 2090, 'ogre_breath': 2101}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.zogre_bones", "count": 2},   # cache param_46 (= wiki)
        {"obj": "obj.zogre_ancestral_bones_ourg", "count": 3},   # wiki  VERIFY: cache param_46=zogre_bones
        {"obj": "obj.zogre_artifacts"},   # wiki  VERIFY: cache param_46=zogre_bones
    ],
    "tertiary": [
        {"obj": "obj.rag_zogre_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.champions_challenge_zombie", "num": 1, "den": 5000},   # wiki
    ],
}

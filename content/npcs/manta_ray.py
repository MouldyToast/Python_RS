# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Manta ray."""
template = "melee"
npc_ids = [15220]
max_hit = 8                    # wiki
attack_rate = 4                # cache param_14
attack_style = 'slash'        # wiki
respawn = 50                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 155, "strength": 75, "defence": 40, "hitpoints": 194, "magic": 1, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 50, "dstandard": 50, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": False, "thrall": False, "burn": False, "venom_resistance": 100}   # wiki
examine = 'Might be feeling a little flat.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 13265   # npc_mantaray01_attack01
block_anim = 13263    # npc_mantaray01_idle01 (idle fallback)
death_anim = 13266    # npc_mantaray01_death01
extra_anims = {'npc_mantaray01_death_loop01': 13267}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Toadflax seed' rarity='1/{{#expr:1/({{#var:rareseed}}*216) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Irit seed' rarity='1/{{#expr:1/({{#var:rareseed}}*148) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Belladonna seed' rarity='1/{{#expr:1/({{#var:rareseed}}*143) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Avantoe seed' rarity='1/{{#expr:1/({{#var:rareseed}}*103) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Poison ivy seed' rarity='1/{{#expr:1/({{#var:rareseed}}*101) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Cactus seed' rarity='1/{{#expr:1/({{#var:rareseed}}*96) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Potato cactus seed' rarity='1/{{#expr:1/({{#var:rareseed}}*70) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Kwuarm seed' rarity='1/{{#expr:1/({{#var:rareseed}}*69) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Snapdragon seed' rarity='1/{{#expr:1/({{#var:rareseed}}*46 + {{#var:treeseed}}*28) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Cadantine seed' rarity='1/{{#expr:1/({{#var:rareseed}}*32) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Lantadyme seed' rarity='1/{{#expr:1/({{#var:rareseed}}*23) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Snape grass seed' rarity='1/{{#expr:1/({{#var:rareseed}}*20) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Dwarf weed seed' rarity='1/{{#expr:1/({{#var:rareseed}}*14) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Torstol seed' rarity='1/{{#expr:1/({{#var:rareseed}}*9 + {{#var:treeseed}}*22) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Ranarr seed' rarity='1/{{#expr:1/({{#var:treeseed}}*30) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Watermelon seed' rarity='1/{{#expr:1/({{#var:treeseed}}*21) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Willow seed' rarity='1/{{#expr:1/({{#var:treeseed}}*20) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Mahogany seed' rarity='1/{{#expr:1/({{#var:treeseed}}*18) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Maple seed' rarity='1/{{#expr:1/({{#var:treeseed}}*18) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Teak seed' rarity='1/{{#expr:1/({{#var:treeseed}}*18) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Yew seed' rarity='1/{{#expr:1/({{#var:treeseed}}*18) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Papaya tree seed' rarity='1/{{#expr:1/({{#var:treeseed}}*14) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Magic seed' rarity='1/{{#expr:1/({{#var:treeseed}}*11) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Palm tree seed' rarity='1/{{#expr:1/({{#var:treeseed}}*10) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Spirit seed' rarity='1/{{#expr:1/({{#var:treeseed}}*8) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Dragonfruit tree seed' rarity='1/{{#expr:1/({{#var:treeseed}}*6) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Celastrus seed' rarity='1/{{#expr:1/({{#var:treeseed}}*4) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Redwood tree seed' rarity='1/{{#expr:1/({{#var:treeseed}}*4) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy guam leaf' rarity='1/{{#expr:1/({{#var:hdt}}*32) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy marrentill' rarity='1/{{#expr:1/({{#var:hdt}}*24) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy tarromin' rarity='1/{{#expr:1/({{#var:hdt}}*18) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy harralander' rarity='1/{{#expr:1/({{#var:hdt}}*14) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy ranarr weed' rarity='1/{{#expr:1/({{#var:hdt}}*11 + {{#var:usefulHdt}}*4) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy irit leaf' rarity='1/{{#expr:1/({{#var:hdt}}*8) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy avantoe' rarity='1/{{#expr:1/({{#var:hdt}}*6 + {{#var:usefulHdt}}*5) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy kwuarm' rarity='1/{{#expr:1/({{#var:hdt}}*5) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy cadantine' rarity='1/{{#expr:1/({{#var:hdt}}*4) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy lantadyme' rarity='1/{{#expr:1/({{#var:hdt}}*3) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy dwarf weed' rarity='1/{{#expr:1/({{#var:hdt}}*3) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy snapdragon' rarity='1/{{#expr:1/({{#var:usefulHdt}}*4) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy torstol' rarity='1/{{#expr:1/({{#var:usefulHdt}}*3) round 1'
drops = {
    "pre_roll": [
        {"obj": "obj.ray_barbs", "num": 1, "den": 20},   # wiki
    ],
    "main": {
        "total": 99,
        "entries": [
            {"obj": "obj.raw_mantaray", "weight": 15, "count": 1},   # wiki
            {"obj": "obj.cert_bucket_sand", "weight": 5, "count": "10..15", "noted": True},   # wiki
            {"obj": "obj.cert_seaweed", "weight": 5, "count": "10..15", "noted": True},   # wiki
            {"shared": "combatHerb", "weight": 4},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.coral_pillar_frag", "num": 16, "den": 297},   # wiki
            {"obj": "obj.coral_umbral_frag", "num": 8, "den": 297},   # wiki
            {"obj": "obj.camphor_seed", "num": 15, "den": 1980},   # wiki
            {"obj": "obj.ironwood_seed", "num": 4, "den": 1980},   # wiki
            {"obj": "obj.rosewood_seed", "num": 1, "den": 1980},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.sailing_manta_ray_skin", "num": 1, "den": 10},   # wiki
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 120, "clue": "hard"},   # wiki
    ],
}

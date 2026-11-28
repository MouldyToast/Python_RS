# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Shellbane gryphon."""
template = "ranged"
npc_ids = [14860]
ammo = "bronze_arrow"          # inferred: generic seed        VERIFY
attack_rate = 5                # cache param_14
attack_style = 'melee, ranged'        # wiki
respawn = 20                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("wind", 50)   # wiki
stats = {"attack": 160, "strength": 210, "defence": 120, "hitpoints": 400, "magic": 100, "ranged": 150}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 20, "dstab": 10, "dslash": 20, "dcrush": 40, "dmagic": 100, "dlight": 60, "dstandard": 60, "dheavy": 60}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 400.0, "category": 'Gryphons, Bosses', "masters": ['vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = 'A calamity to all tortugan-kind.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 12552   # gryphon_boss_melee_attack01
block_anim = 12548    # gryphon_boss_idle01 (idle fallback)
death_anim = 12557    # gryphon_boss_death01
attack_sounds = ['synth_10767', 'synth_10763']
death_sounds = ['synth_10761', 'synth_10759', 'synth_10760']
extra_anims = {'gryphon_boss_spawn01': 12546, 'gryphon_boss_ranged01': 12554}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Potato seed' rarity='1/{{#expr:1/({{#var:allotseed}}*64) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Onion seed' rarity='1/{{#expr:1/({{#var:allotseed}}*32) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Cabbage seed' rarity='1/{{#expr:1/({{#var:allotseed}}*16) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tomato seed' rarity='1/{{#expr:1/({{#var:allotseed}}*8 + {{#var:allotseedgood}}*8) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Sweetcorn seed' rarity='1/{{#expr:1/({{#var:allotseed}}*4 + {{#var:allotseedgood}}*4) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Strawberry seed' rarity='1/{{#expr:1/({{#var:allotseed}}*2 + {{#var:allotseedgood}}*2) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Watermelon seed' rarity='1/{{#expr:1/({{#var:allotseed}}*1 + {{#var:allotseedgood}}*1) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Snape grass seed' rarity='1/{{#expr:1/({{#var:allotseed}}*1 + {{#var:allotseedgood}}*1) round 1}}'
# drops VERIFY (scraper): shared herb: unparseable access rate ''
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy guam leaf' rarity='1/{{#expr:1/({{#var:herb}}*32) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy marrentill' rarity='1/{{#expr:1/({{#var:herb}}*24) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy tarromin' rarity='1/{{#expr:1/({{#var:herb}}*18) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy harralander' rarity='1/{{#expr:1/({{#var:herb}}*14) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy ranarr weed' rarity='1/{{#expr:1/({{#var:herb}}*11) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy irit leaf' rarity='1/{{#expr:1/({{#var:herb}}*8) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy avantoe' rarity='1/{{#expr:1/({{#var:herb}}*6) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy kwuarm' rarity='1/{{#expr:1/({{#var:herb}}*5 + {{#var:combatherb}}*5) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy cadantine' rarity='1/{{#expr:1/({{#var:herb}}*4 + {{#var:combatherb}}*4) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy lantadyme' rarity='1/{{#expr:1/({{#var:herb}}*3 + {{#var:combatherb}}*3) round 1}}'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy dwarf weed' rarity='1/{{#expr:1/({{#var:herb}}*3 + {{#var:combatherb}}*4) round 1}}'
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Clue scroll (elite)' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Reward casket (elite)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.gryphon_feather", "count": "7..10"},   # wiki  VERIFY: cache param_46=big_bones
    ],
    "pre_roll": [
        {"obj": "obj.belles_folly_tarnished", "num": 1, "den": 256},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.rune_claws", "weight": 10, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.rune_scimitar", "weight": 8, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.adamant_cannonball", "weight": 8, "count": "35..50", "rolls": 2},   # wiki
            {"obj": "obj.rune_cannonball", "weight": 6, "count": "20..30", "rolls": 2},   # wiki
            {"obj": "obj.raw_swordfish", "weight": 14, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.sweetcorn", "weight": 10, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.watermelon", "weight": 10, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.raw_seaturtle", "weight": 4, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.coral_elkhorn_frag", "weight": 1, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.coral_pillar_frag", "weight": 1, "count": 1, "rolls": 2},   # wiki
            {"obj": "obj.gryphon_feather", "weight": 11, "count": "35..50", "rolls": 2},   # wiki
            {"obj": "obj.shark_lure", "weight": 10, "count": "3..5", "rolls": 2},   # wiki
            {"obj": "obj.basket_empty", "weight": 3, "count": 1, "rolls": 2},   # wiki
            {"shared": "gem", "weight": 1},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.jar_of_feathers", "num": 1, "den": 2000},   # wiki
        # {"num": 1, "den": 3000},  # VERIFY unresolved: wiki name 'Gull (pet)'
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 200, "clue": "elite"},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

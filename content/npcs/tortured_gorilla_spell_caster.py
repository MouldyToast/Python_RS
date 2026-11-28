# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Tortured gorilla — spell caster."""
template = "spell_caster"
npc_ids = [7150, 7151]
spell = "wind_blast"          # inferred: wiki max_hit=13        VERIFY
max_hit = 13                    # wiki
attack_rate = 5                # cache param_14
attack_style = 'magic, ranged, crush'        # wiki
respawn = 100                   # wiki
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 105, "strength": 95, "defence": 95, "hitpoints": 210, "magic": 95, "ranged": 95}   # wiki
bonuses = {"attbns": 22, "strbns": 16, "amagic": 20, "mbns": 16, "arange": 22, "rngbns": 16, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 25, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 210.0, "category": 'Monkeys', "masters": ['turael', 'spria']}   # wiki
xp_bonus = 12.5   # wiki
examine = "One of Glough's tortured creations."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 64      # demon_attack
block_anim = 7224     # demonic_gorilla_defend
death_anim = 7229     # demonic_gorilla_death
death_anim_ticks = 1
extra_anims = {'demon_block': 65, 'demon_death': 67, 'demon_death_greater': 68, 'demon_spawn_fly': 1539, 'demon_spawn_attack': 1540, 'demon_spawn_death': 1541, 'demon_spawn_parry': 1542, 'demon_spawn_spotanim': 1543, 'demon_update_fireball_spotanim': 4631, 'demon_attack_greater': 4644, 'demon_update_defend': 4676, 'demon_update_death': 4677, 'demon_update_attack': 4678, 'demon_update_attack_greater': 4679, 'demon_update_attack_lesser': 4680}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy kwuarm' rarity='1/{{#expr:1/(40*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy cadantine' rarity='1/{{#expr:1/(32*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy dwarf weed' rarity='1/{{#expr:1/(32*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy lantadyme' rarity='1/{{#expr:1/(24*{{#var:herbbase}}) round 1'
drops = {
    "always": [
        {"obj": "obj.big_bones"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 1000,
        "entries": [
            {"obj": "obj.rune_med_helm", "weight": 41, "count": 1},   # wiki
            {"obj": "obj.rune_scimitar", "weight": 22, "count": 1},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_adamantite", "weight": 86, "count": 1},   # wiki
            {"obj": "obj.cosmicrune", "weight": 76, "count": "20..30"},   # wiki
            {"obj": "obj.earthrune", "weight": 72, "count": "400..600"},   # wiki
            {"obj": "obj.deathrune", "weight": 69, "count": "10..20"},   # wiki
            {"obj": "obj.javelin_shaft", "weight": 86, "count": "100..300"},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 54, "count": "1..2", "noted": True},   # wiki
            {"obj": "obj.cert_ruby", "weight": 53, "count": "2..3", "noted": True},   # wiki
            {"obj": "obj.rune_javelin_head", "weight": 46, "count": 10},   # wiki
            {"obj": "obj.dragon_javelin_head", "weight": 46, "count": 5},   # wiki
            {"obj": "obj.shark", "weight": 92, "count": 1},   # wiki
            {"obj": "obj.1doseprayerrestore", "weight": 61, "count": 1},   # wiki
            {"obj": "obj.coins", "weight": 96, "count": "1000..2000"},   # wiki
            {"shared": "rareDrop", "weight": 7},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.zenyte_shard", "num": 1, "den": 3000},   # wiki
            {"obj": "obj.ballista_limbs", "num": 1, "den": 5000},   # wiki
            {"obj": "obj.ballista_spring", "num": 1, "den": 5000},   # wiki
            {"obj": "obj.ballista_frame_light", "num": 1, "den": 7500},   # wiki
            {"obj": "obj.ballista_frame_heavy", "num": 1, "den": 15000},   # wiki
            {"obj": "obj.ballista_rope", "num": 1, "den": 15000},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 300, "clue": "hard"},   # wiki
        {"obj": "obj.dorgesh_construction_bone", "num": 1, "den": 400},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 1500, "clue": "elite"},   # wiki
        {"obj": "obj.dorgesh_construction_bone_curved", "num": 2, "den": 10025},   # wiki
    ],
}

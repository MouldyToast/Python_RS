# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Demonic gorilla — spell caster."""
template = "spell_caster"
npc_ids = [7144, 7145, 7146, 7147, 7148, 7149]
spell = "fire_wave"          # inferred: cb=275        VERIFY
attack_rate = 5                # cache param_14
attack_style = 'crush, ranged, magic'        # wiki
# max_hit above is first of wiki "31 (normal), 40 (special attack)" (multi-style)   VERIFY
respawn = 100                   # wiki
aggressive = False             # wiki
attributes = ['demon']                # wiki
elemental_weakness = ("water", 35)   # wiki
stats = {"attack": 205, "strength": 195, "defence": 200, "hitpoints": 380, "magic": 195, "ranged": 195}   # wiki
bonuses = {"attbns": 43, "strbns": 29, "amagic": 40, "mbns": 29, "arange": 43, "rngbns": 29, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 20, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 408.5, "category": 'Black Demons, Monkeys', "masters": ['turael', 'spria', 'chaeldar', 'steve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False}   # wiki
xp_bonus = 7.5   # wiki
examine = "One of Glough's demonic creations."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 64      # demon_attack
block_anim = 7224     # demonic_gorilla_defend
death_anim = 7229     # demonic_gorilla_death
death_anim_ticks = 1
extra_anims = {'demon_block': 65, 'demon_death': 67, 'demon_death_greater': 68, 'demon_spawn_fly': 1539, 'demon_spawn_attack': 1540, 'demon_spawn_death': 1541, 'demon_spawn_parry': 1542, 'demon_spawn_spotanim': 1543, 'demon_update_fireball_spotanim': 4631, 'demon_attack_greater': 4644, 'demon_update_defend': 4676, 'demon_update_death': 4677, 'demon_update_attack': 4678, 'demon_update_attack_greater': 4679, 'demon_update_attack_lesser': 4680}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy kwuarm' rarity='1/{{#expr:1/(40*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy cadantine' rarity='1/{{#expr:1/(32*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy lantadyme' rarity='1/{{#expr:1/(24*{{#var:herbbase}}) round 1'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grimy dwarf weed' rarity='1/{{#expr:1/(32*{{#var:herbbase}}) round 1'
drops = {
    "always": [
        {"obj": "obj.malicious_ashes"},   # cache param_46 (= wiki)
    ],
    "main": {
        "total": 500,
        "entries": [
            {"obj": "obj.ballista_limbs", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.ballista_spring", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.rune_platelegs", "weight": 35, "count": 1},   # wiki
            {"obj": "obj.rune_plateskirt", "weight": 35, "count": 1},   # wiki
            {"obj": "obj.rune_chainbody", "weight": 20, "count": 1},   # wiki
            {"obj": "obj.dragon_scimitar", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.lawrune", "weight": 35, "count": "50..75"},   # wiki
            {"obj": "obj.deathrune", "weight": 35, "count": "50..75"},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite", "weight": 25, "count": "100..150"},   # wiki
            {"obj": "obj.3doseprayerrestore", "weight": 40, "count": 2},   # wiki
            {"obj": "obj.shark", "weight": 35, "count": "2..3"},   # wiki
            {"obj": "obj.coins", "weight": 25, "count": "5000..10000"},   # wiki
            {"obj": "obj.2dosepotionofsaradomin", "weight": 25, "count": 1},   # wiki
            {"obj": "obj.cert_adamantite_bar", "weight": 20, "count": 6, "noted": True},   # wiki
            {"obj": "obj.javelin_shaft", "weight": 25, "count": "750..1250"},   # wiki
            {"obj": "obj.rune_javelin_head", "weight": 25, "count": "45..55"},   # wiki
            {"obj": "obj.dragon_javelin_head", "weight": 25, "count": "27..33"},   # wiki
            {"obj": "obj.cert_diamond", "weight": 17, "count": "4..6", "noted": True},   # wiki
            {"obj": "obj.cert_runite_bar", "weight": 15, "count": 3, "noted": True},   # wiki
            {"shared": "rareDrop", "weight": 5},   # wiki
        ],
        "separate_rolls": [
            {"obj": "obj.zenyte_shard", "num": 1, "den": 300},   # wiki
            {"obj": "obj.ballista_frame_light", "num": 1, "den": 750},   # wiki
            {"obj": "obj.ballista_frame_heavy", "num": 1, "den": 1500},   # wiki
            {"obj": "obj.ballista_rope", "num": 1, "den": 1500},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.trail_clue_hard_map001", "num": 1, "den": 100, "clue": "hard"},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 500, "clue": "elite"},   # wiki
    ],
}

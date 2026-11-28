# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Superior venator."""
template = "melee"
npc_ids = [15770]
attack_rate = 5                # cache param_14
attack_style = 'stab'        # wiki
# max_hit above is first of wiki "21 (Melee/ranged), 40 (Shriek)" (multi-style)   VERIFY
aggressive = False             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 200, "strength": 200, "defence": 120, "hitpoints": 345, "magic": 100, "ranged": 75}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": -5, "dslash": 60, "dcrush": 130, "dmagic": 110, "dlight": -5, "dstandard": -5, "dheavy": -5}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 3622.5, "category": 'Vampyres', "masters": ['mazchna', 'vannaka', 'chaeldar', 'konar', 'nieve', 'duradel']}   # wiki
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": True, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 2.5   # wiki
examine = 'Larger, toothier, bloodthirstier dog.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 14049   # npc_venator_spit_attack01
block_anim = 14041    # npc_venator_idle01 (idle fallback)
death_anim = 14045    # npc_venator_death01
extra_anims = {'npc_venator_melee_attack01': 14046, 'npc_venator_special01': 14050}   # db — review for spec use

# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished 2h sword' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished amulet' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished battleaxe' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished halberd' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished longsword' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished necklace' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished bracelet' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished ring' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Tarnished spear' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Adamantite ore' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Blood sac' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Coins' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Fine fish offcuts' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Fish offcuts' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Grapevine (item)' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Hard leather' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Jug of wine' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Letvek' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Mithril ore' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Mort myre fungus' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Orikalkum gravel' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Runite ore' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Stymphike feather' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Venator fang' rarity='Unknown'
# drops VERIFY (scraper): main row skipped, unparseable rarity: 'Venator tooth' rarity='Unknown'
# drops VERIFY (scraper): shared gem: unparseable access rate ''
# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Venator heart' (conditional — see wiki raritynotes)
# drops VERIFY (scraper): clue (elite): unparseable rarity 'Unknown'
drops = {
    "always": [
        {"obj": "obj.bones"},   # wiki
    ],
    "pre_roll": [
        {"obj": "obj.blood_shard", "num": 1, "den": 5},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
    "brimstone_key_roll_konar_bonus": True,   # wiki (deferred hook)
}

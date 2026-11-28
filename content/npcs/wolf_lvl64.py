# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Wolf."""
template = "melee"
npc_ids = [106, 3912]
max_hit = 6                    # wiki
attack_rate = 4                # wiki attack_speed
attack_style = 'stab'        # wiki
respawn = 90                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("fire", 25)   # wiki
stats = {"attack": 50, "strength": 55, "defence": 52, "hitpoints": 69, "magic": 1, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 0, "dslash": 0, "dcrush": 0, "dmagic": 0, "dlight": 0, "dstandard": 0, "dheavy": 0}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 69.0, "category": 'Wolves', "masters": ['turael', 'spria', 'mazchna']}   # wiki
examine = "Not man's best friend."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 6559    # dog_update_wolf_attack
block_anim = 6557     # dog_update_wolf_defend
death_anim = 6558     # dog_update_wolf_death
death_anim_ticks = 5
extra_anims = {'dog_update_wolf_death_quick': 8335}   # db — review for spec use

# drops VERIFY (scraper): clue (beginner): unparseable rarity 'Rare'
drops = {
    "always": [
        {"obj": "obj.wolf_bones"},   # cache param_46 (= wiki)
    ],
    "tertiary": [
        {"obj": "obj.rag_wolf_bone", "num": 1, "den": 4},   # wiki
        {"obj": "obj.looting_bag", "num": 1, "den": 6, "condition": "wilderness"},   # wiki
    ],
}

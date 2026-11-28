# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Kolodion — spell caster."""
# classification: wiki attack_style override ('magic')
template = "spell_caster"
npc_ids = [1607]
spell = "fire_wave"          # inferred: wiki max_hit=20        VERIFY
max_hit = 20                    # wiki
attack_rate = 7                # wiki attack_speed
attack_style = 'magic'        # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 69, "strength": 78, "defence": 47, "hitpoints": 78, "magic": 70, "ranged": 1}   # wiki
slayer = {"category": 'No'}   # wiki
poisonous = {"damage": None}   # wiki — damage unknown   VERIFY
examine = "He's a shape-shifter."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 5327    # spider_update_attack
block_anim = 5320     # spider_update_defend_large
death_anim = 5321     # spider_update_death_large
death_anim_ticks = 3
extra_anims = {'spider_update_attack_large': 5319, 'spider_update_defend': 5328, 'spider_update_death': 5329, 'spider_update_tbw_bush_attack': 5333}   # db — review for spec use

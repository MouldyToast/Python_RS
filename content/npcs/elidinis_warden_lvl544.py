# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Elidinis' Warden — spell caster."""
template = "spell_caster"
npc_ids = [11763]
spell = "fire_wave"          # inferred: wiki max_hit=26        VERIFY
max_hit = 26                    # wiki
attack_rate = 7                # wiki attack_speed
attack_style = 'melee, ranged, magic'        # wiki
aggressive = True             # wiki
attributes = ['amascutnpc']                # wiki
elemental_weakness = ("earth", 50)   # wiki
stats = {"attack": 150, "strength": 150, "defence": 150, "hitpoints": 880, "magic": 150, "ranged": 150}   # wiki
bonuses = {"attbns": 0, "strbns": 40, "amagic": 230, "mbns": 40, "arange": 300, "rngbns": 40, "dstab": 40, "dslash": 40, "dcrush": 20, "dmagic": 20, "dlight": 20, "dstandard": 20, "dheavy": 20}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
xp_bonus = 10.0   # wiki
examine = 'An ancient automaton imbued with the power of Elidinis.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9674    # npc_wardens_attackleft01
block_anim = 9683     # npc_wardens_charging01 (idle fallback)
death_anim = 9662     # npc_wardens_death01
attack_sounds = ['synth_6046', 'synth_6093', 'synth_6151']
death_sounds = ['synth_6214', 'synth_6080', 'synth_6209', 'synth_6245', 'synth_6035', 'synth_6064', 'synth_6265', 'synth_6049']
extra_anims = {'npc_wardens_stomp01': 9658, 'npc_wardens_melee01': 9659, 'npc_wardens_ranged01': 9660, 'npc_wardens_magic01': 9661, 'npc_wardens_special01': 9666, 'npc_wardens_attackleft02': 9675, 'npc_wardens_attackright01': 9676, 'npc_wardens_attackright02': 9677, 'npc_wardens_attackcenter01': 9678, 'npc_wardens_attackcenter02': 9679, 'npc_wardens_charge01': 9682}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.toa_book_wardens"},   # wiki
    ],
}

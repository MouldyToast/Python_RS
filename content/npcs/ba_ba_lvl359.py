# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""Ba-Ba."""
# classification: low confidence  VERIFY
template = "melee"
npc_ids = [11778, 11779, 11780]
max_hit = 24                    # wiki
attack_rate = 6                # cache param_14
attack_style = 'crush, ranged'        # wiki
aggressive = True             # wiki
attributes = ['amascutnpc']                # wiki
elemental_weakness = None      # wiki
stats = {"attack": 150, "strength": 160, "defence": 80, "hitpoints": 380, "magic": 100, "ranged": 0}   # wiki
bonuses = {"attbns": 0, "strbns": 26, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 80, "dslash": 160, "dcrush": 240, "dmagic": 280, "dlight": 200, "dstandard": 200, "dheavy": 120}   # wiki (cache params win at runtime until file-first refactor)
immunities = {"poison": False, "venom": False, "cannon": True, "thrall": False, "burn": False, "poison_resistance": 100, "venom_resistance": 100}   # wiki
examine = "A big ol' monke."   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 9742    # npc_mandrill_attack_melee
block_anim = 9741     # npc_mandrill_idle (idle fallback)
attack_sounds = ['synth_6009', 'synth_5984', 'synth_6004']
extra_anims = {'npc_mandrill_attack_ranged_01': 9744, 'npc_mandrill_attack_ranged_02': 9745, 'npc_mandrill_attack_magic': 9746, 'npc_mandrill_attack_magic_02': 9747, 'npc_mandrill_attack_special_jump01': 9748, 'npc_mandrill_attack_special_ranged01': 9749, 'npc_mandrill_attack_special_idle01': 9750, 'npc_mandrill_attack_special_end01': 9751, 'npc_mandrill_spawn01': 9752, 'npc_mandrill_spawn02': 9753}   # db — review for spec use

drops = {
    "always": [
        {"obj": "obj.toa_book_baba"},   # wiki
        {"obj": "obj.toa_baba_banana"},   # wiki
    ],
}

# content/npcs — generated 2026-07-18 by npc_content_generator v5.1

"""King Black Dragon — BOSS. TODO: port from OpenRune (content/bosses/... sitting 6)."""
template = "boss"
spec = None  # hand-written spec in content/bosses/
npc_ids = [239]
attack_style = 'stab, dragonfire'        # wiki
# max_hit above is first of wiki "25 (Melee), 65 (Dragonfire)" (multi-style)   VERIFY
respawn = 16                   # wiki
aggressive = True             # wiki
attributes = []                # wiki
elemental_weakness = ("water", 50)   # wiki
stats = {"attack": 240, "strength": 240, "defence": 240, "hitpoints": 240, "magic": 240, "ranged": 1}   # wiki
bonuses = {"attbns": 0, "strbns": 0, "amagic": 0, "mbns": 0, "arange": 0, "rngbns": 0, "dstab": 40, "dslash": 90, "dcrush": 90, "dmagic": 80, "dlight": 70, "dstandard": 70, "dheavy": 40}   # wiki (cache params win at runtime until file-first refactor)
slayer = {"xp": 258.0, "category": 'Black Dragons, Bosses', "masters": ['konar', 'nieve', 'duradel']}   # wiki
poisonous = {"damage": 8}   # wiki — poisons the player on hit
xp_bonus = 7.5   # wiki
examine = 'One of the biggest, meanest dragons around.'   # wiki

# anims — scraper db (cache seq match + rsmod toml overrides); source: db
attack_anim = 80      # dragon_attack
block_anim = 89       # dragon_block
death_anim = 92       # dragon_death
death_anim_ticks = 5
attack_sounds = ['synth_3752']
extra_anims = {'dragon_firebreath_all_attack': 81, 'dragon_firebreath_left_attack': 82, 'dragon_firebreath_right_attack': 83, 'dragon_firebreath_middle_attack': 84, 'dragon_firebreath_attack': 86, 'dragon_head_attack': 91, 'dragon_halberd_special_attack': 1203, 'dragon_ranged_attacks': 1990, 'dragon_warhammer_sa_spotanim': 2261, 'dragon_two_handed_sword': 3157, 'dragon_two_handed_sword_blast_spotanim': 3158, 'dragon_block_kbd': 4638, 'dragon_death_elvarg': 4642, 'dragon_claws_spot': 5749, 'dragon_slayer_qip_death1': 6631, 'dragon_slayer_qip_death2': 6632, 'dragon_slayer_qip_death3': 6633, 'dragon_slayer_qip_skel_death': 6634, 'dragon_slayer_qip_magic_door_ready': 6635, 'dragon_slayer_qip_magic_door_open': 6636, 'dragon_slayer_qip_magic_door_closing': 6637, 'dragon_slayer_qip_candle_fire': 6638, 'dragon_slayer_qip_fire': 6645, 'dragon_slayer_qip_fire1x1': 6646, 'dragon_slayer_qip_fire_impact': 6647, 'dragon_slayer_child_death': 6666, 'dragon_slayer_qip_fire1x1_long': 8187, 'dragon_slayer_qip_fire1x1_noloop': 12093}   # db — review for spec use

# drops VERIFY (scraper): tertiary 'Always' row kept out: 'Key (elite)' (conditional — see wiki raritynotes)
drops = {
    "always": [
        {"obj": "obj.dragon_bones"},   # cache param_46 (= wiki)
        {"obj": "obj.dragonhide_black", "count": 2},   # wiki  VERIFY: cache param_46=dragon_bones
    ],
    "pre_roll": [
        {"obj": "obj.dragon_pickaxe", "num": 1, "den": 1000},   # wiki
    ],
    "main": {
        "total": 128,
        "entries": [
            {"obj": "obj.rune_longsword", "weight": 10, "count": 1},   # wiki
            {"obj": "obj.adamant_platebody", "weight": 9, "count": 1},   # wiki
            {"obj": "obj.adamant_kiteshield", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.dragon_med_helm", "weight": 1, "count": 1},   # wiki
            {"obj": "obj.firerune", "weight": 5, "count": 300},   # wiki
            {"obj": "obj.airrune", "weight": 10, "count": 300},   # wiki
            {"obj": "obj.iron_arrow", "weight": 10, "count": 690},   # wiki
            {"obj": "obj.xbows_crossbow_bolts_runite", "weight": 10, "count": "10..20"},   # wiki
            {"obj": "obj.lawrune", "weight": 5, "count": 30},   # wiki
            {"obj": "obj.bloodrune", "weight": 5, "count": 30},   # wiki
            {"obj": "obj.cert_yew_logs", "weight": 10, "count": 150, "noted": True},   # wiki
            {"obj": "obj.adamantite_bar", "weight": 5, "count": 3},   # wiki
            {"obj": "obj.runite_bar", "weight": 3, "count": 1},   # wiki
            {"obj": "obj.cert_gold_ore", "weight": 2, "count": 100, "noted": True},   # wiki
            {"obj": "obj.amulet_of_power", "weight": 7, "count": 1},   # wiki
            {"obj": "obj.dragon_arrowheads", "weight": 5, "count": "5..14"},   # wiki
            {"obj": "obj.dragon_dart_tip", "weight": 5, "count": "5..14"},   # wiki
            {"obj": "obj.dragon_javelin_head", "weight": 5, "count": 15},   # wiki
            {"obj": "obj.xbows_crossbow_limbs_runite", "weight": 4, "count": 1},   # wiki
            {"obj": "obj.shark", "weight": 4, "count": 4},   # wiki
            {"shared": "rareDrop", "weight": 8},   # wiki
        ],
    },
    "tertiary": [
        {"obj": "obj.poh_trophydrop_kbd", "num": 1, "den": 128},   # wiki
        {"obj": "obj.trail_elite_emote_exp1", "num": 1, "den": 450, "clue": "elite"},   # wiki
        {"obj": "obj.kbdpet", "num": 1, "den": 3000},   # wiki
        {"obj": "obj.dragonfire_visage", "num": 1, "den": 5000},   # wiki
    ],
    "brimstone_key_roll": True,   # wiki (deferred hook)
}

# Uncomment when hand-writing the spec (api/bosses lands at sitting 3):
# from api.bosses.dsl.boss_dsl import boss, ability, phase, weighted
# from api.bosses.spec.effect import Anim, Hit, Projectile
# from api.bosses.spec.condition import WithinMeleeRange
# from api.bosses.spec.damage_expr import Roll
#
# spec = boss(...)
spec = None  # boss stub — routes legacy until hand-written (startup INFO)

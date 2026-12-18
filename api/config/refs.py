"""
api/config/refs.py — shared client references for interfaces, player variables, and CS2.

Replaces runtime name resolution (_Resolver, install_auto_handlers,
install_settings_dropdowns) with explicit declarations. Nothing here is
discovered at boot. verify() checks declared symbols against osrs-dumps.

Modelled on rsmod's api/config/refs/Base*.kt (BaseComponents, BaseVarps,
BaseVarBits). rsmod declares each type by internal name plus an identity
hash and resolves it once at startup, failing loudly on a mismatch
(ComponentReferenceResolver -> CacheTypeHashMismatch). verify() below is
the same idea against osrs-dumps symbol data.

Comp is a 2-element tuple subclass, so every existing call site keeps
working unchanged:

    comp[0], comp[1]                  -> iface, child
    on_if_button_id(bus, *comp, fn)   -> unpacks
    COMPONENT_EVENTS[comp]            -> hashes as (iface, child)

Migration: replace `res.comp("settings_side:runmode")` with
`components.settings_side_runmode`. Nothing else in the call site changes.
"""

import logging

logger = logging.getLogger("rsprox.refs")


class Comp(tuple):
    """A 2-element (interface_id, child_id) tuple that also carries its name.

    It MUST be exactly two elements long. Call sites do:

        on_if_button_id(bus, *comp, fn)

    so anything that widens the tuple silently breaks every unpack site with
    a "takes 4 positional arguments but 5 were given" TypeError. That is
    what a 3-field NamedTuple did here originally.

    The name is an attribute, not a tuple field, so it is invisible to
    iteration, len(), and unpacking, while still being available to
    verify() and __repr__. Equality and hashing are inherited from tuple
    unchanged, which is what makes a Comp and a raw (iface, child) tuple
    interchangeable as dict keys in both directions.
    """

    # No __slots__: a tuple subtype cannot declare non-empty __slots__, and
    # declaring an empty one removes __dict__ and makes `self.name = name`
    # fail at class-definition time. The per-instance __dict__ costs ~100
    # bytes across ~161 constants, which is nothing.

    def __new__(cls, iface, child, name=""):
        self = super().__new__(cls, (iface, child))
        self.name = name
        return self

    @property
    def iface(self):
        return self[0]

    @property
    def child(self):
        return self[1]

    def __repr__(self):
        return f"{self.name or 'comp'}({self[0]}:{self[1]})"


# ---------------------------------------------------------------------------
# Interfaces
# ---------------------------------------------------------------------------

class interfaces:
    """Top-level and overlay interface ids (osrs-dumps symbols/interface.sym).

    Legacy attribute names map to their dump symbols in _INTERFACE_ALIASES.
    Top-level and overlay symbols also come from their dedicated tables.
    """
    toplevel_osrs_stretch   = 161
    toplevel_fixed          = 548
    toplevel_osrs_modern    = 164

    all_settings            = 134
    autocast                = 201
    account                 = 109
    chatbox                 = 162
    combat_interface        = 593
    gravestone_retrieval    = 602
    emote                   = 216
    friends                 = 429
    questlist               = 399
    area_task               = 259
    inventory               = 149
    logout                  = 182
    magic_spellbook         = 218
    music                   = 239
    orbs                    = 160
    orbs_nomap              = 895
    pm_chat                 = 163
    worldmap                = 595
    # toplevel_display — a complete 4th gameframe (all 33 slots that 161
    # has). Hosts the fullscreen world map: [proc,worldmap_window_set]
    # branches on `~toplevel_getcomponents = enum_1132`, which resolves to
    # `if_gettop = toplevel_display`, and forces the map window to fill the
    # frame instead of floating. Not a display-mode option — it is never a
    # GAMEFRAME_BY_MODE target.
    toplevel_display        = 165
    prayerbook              = 541
    settings_side           = 116
    chatchannel_current     = 7
    side_channels           = chatchannel_current
    side_journal            = 629
    skill_guide_v2          = 860
    stats                   = 320
    wornitems               = 387
    worldswitcher           = 69
    xpdrops_setup           = 137
    xp_drops                = 122
    account_summary         = 712
    autocast_picker         = 201
    chatmenu                = 219
    deathkeep               = 4
    equipment               = 84
    quickprayer             = 77
    toa_partylist           = 772
    toa_lobby               = 773
    toa_partydetails        = 774

    bank_depositbox = 192
    bank_side_locks = 906
    bankmain = 12
    bankside = 15
    chat_left = 231
    chat_right = 217
    crafting_gold = 446
    fade_overlay = 174
    fairyrings = 398
    fairyrings_log = 381
    farming_tools = 125
    farming_tools_side = 126
    ge_collect = 402
    ge_history = 383
    ge_offers = 465
    ge_offers_side = 467
    ge_viewonly = 200
    hpbar_hud = 303
    itemsets = 451
    itemsets_side = 430
    notification_display = 660
    objectbox = 193
    omnishop_main = 819
    omnishop_side = 806
    poh_add_room = 212
    poh_furniture_creation = 458
    poh_loading = 71
    poh_options = 370
    port_task_board = 941
    port_task_info = 942
    sailing_boat_cargohold = 943
    sailing_boat_cargohold_side = 944
    sailing_boat_selection = 934
    sailing_customisation = 939
    sailing_log = 935
    sailing_sidepanel = 937
    sailing_spyglass = 936
    screenhighlight = 664
    shared_bank = 724
    shared_bank_side = 725
    shopmain = 300
    shopside = 301
    silver_crafting = 6
    skillmulti = 270
    smithing = 312
    tanner = 324
    telenexus = 19
    telenexus_teleport = 17
    teleport_other = 326
    toa_hud = 481
    tournament_supplies = 100

    welcome_screen = 378
    ehc_worldhop = 896
    popout = 728


# ---------------------------------------------------------------------------
# Components
# ---------------------------------------------------------------------------

class components:
    """Every component referenced by engine or content code.

    Grouped by interface, ordered by child id. Names match
    osrs-dumps/symbols/component.sym exactly -- verify() depends on it.
    """

    # --- account_summary_sidepanel (712) ---
    account_summary_sidepanel_summary_contents         = Comp( 712,    2, "account_summary_sidepanel:summary_contents")
    account_summary_sidepanel_summary_click_layer      = Comp( 712,    3, "account_summary_sidepanel:summary_click_layer")

    # --- autocast (201) ---
    autocast_universe                                  = Comp( 201,    0, "autocast:universe")
    autocast_spells                                    = Comp( 201,    1, "autocast:spells")
    autocast_info                                      = Comp( 201,    2, "autocast:info")

    # --- chatbox (162) ---
    chatbox_chatmodal                                  = Comp( 162,  568, "chatbox:chatmodal")

    # --- chatmenu (219) ---
    chatmenu_options                                   = Comp( 219,    1, "chatmenu:options")

    # --- combat_interface (593) ---
    combat_interface_switch_button = Comp(593, 48, "combat_interface:switch_button")
    combat_interface_title                             = Comp( 593,    3, "combat_interface:title")
    combat_interface_category                          = Comp( 593,    5, "combat_interface:category")
    combat_interface_0                                 = Comp( 593,    6, "combat_interface:0")
    combat_interface_1                                 = Comp( 593,   10, "combat_interface:1")
    combat_interface_2                                 = Comp( 593,   14, "combat_interface:2")
    combat_interface_3                                 = Comp( 593,   18, "combat_interface:3")
    combat_interface_autocast_defensive                = Comp( 593,   23, "combat_interface:autocast_defensive")
    combat_interface_autocast_normal                   = Comp( 593,   28, "combat_interface:autocast_normal")
    combat_interface_retaliate                         = Comp( 593,   32, "combat_interface:retaliate")
    combat_interface_special_attack                    = Comp( 593,   41, "combat_interface:special_attack")
    combat_interface_special_attack_mainhand           = Comp( 593,   57, "combat_interface:special_attack_mainhand")
    combat_interface_special_attack_offhand            = Comp( 593,   67, "combat_interface:special_attack_offhand")

    # --- emote (216) ---
    emote_contents                                     = Comp( 216,    2, "emote:contents")

    # --- equipment (84) ---
    # Worn slots drawn on the equipment-stats screen itself. Mapped by
    # cache enum 2776 (equipment.if3 slot0 onload=wear_initslots(
    # enum_2776, true)) — the parallel of enum 2775 for wornitems (387).
    # Each layer carries events=2046 + op1..op10 in the .if3, so the
    # client sends the click with no server IF_SETEVENTS.
    equipment_slot0                                    = Comp(  84,   10, "equipment:slot0")
    equipment_slot1                                    = Comp(  84,   11, "equipment:slot1")
    equipment_slot2                                    = Comp(  84,   12, "equipment:slot2")
    equipment_slot3                                    = Comp(  84,   13, "equipment:slot3")
    equipment_slot4                                    = Comp(  84,   14, "equipment:slot4")
    equipment_slot5                                    = Comp(  84,   15, "equipment:slot5")
    equipment_slot7                                    = Comp(  84,   16, "equipment:slot7")
    equipment_slot9                                    = Comp(  84,   17, "equipment:slot9")
    equipment_slot10                                   = Comp(  84,   18, "equipment:slot10")
    equipment_slot12                                   = Comp(  84,   19, "equipment:slot12")
    equipment_slot13                                   = Comp(  84,   20, "equipment:slot13")
    equipment_stabatt                                  = Comp(  84,   24, "equipment:stabatt")
    equipment_slashatt                                 = Comp(  84,   25, "equipment:slashatt")
    equipment_crushatt                                 = Comp(  84,   26, "equipment:crushatt")
    equipment_magicatt                                 = Comp(  84,   27, "equipment:magicatt")
    equipment_rangeatt                                 = Comp(  84,   28, "equipment:rangeatt")
    equipment_stabdef                                  = Comp(  84,   30, "equipment:stabdef")
    equipment_slashdef                                 = Comp(  84,   31, "equipment:slashdef")
    equipment_crushdef                                 = Comp(  84,   32, "equipment:crushdef")
    equipment_magicdef                                 = Comp(  84,   33, "equipment:magicdef")
    equipment_rangedef                                 = Comp(  84,   34, "equipment:rangedef")
    equipment_meleestrength                            = Comp(  84,   36, "equipment:meleestrength")
    equipment_rangestrength                            = Comp(  84,   37, "equipment:rangestrength")
    equipment_magicdamage                              = Comp(  84,   38, "equipment:magicdamage")
    equipment_prayer                                   = Comp(  84,   39, "equipment:prayer")
    equipment_typemultiplier                           = Comp(  84,   41, "equipment:typemultiplier")
    equipment_slayermultiplier                         = Comp(  84,   42, "equipment:slayermultiplier")
    equipment_tooltip                                  = Comp(  84,   51, "equipment:tooltip")
    equipment_attackspeedbase                          = Comp(  84,   52, "equipment:attackspeedbase")
    equipment_attackspeedactual                        = Comp(  84,   53, "equipment:attackspeedactual")

    # --- equipment_side (85) ---
    # An empty layer in equipment_side.if3 — every child is created by
    # CS2 149 interface_inv_init at open time.
    equipment_side_items                               = Comp(  85,    0, "equipment_side:items")

    # --- inventory (149) ---
    inventory_items                                    = Comp( 149,    0, "inventory:items")

    # --- logout (182) ---
    logout_world_switcher                              = Comp( 182,    3, "logout:world_switcher")
    logout_logout                                      = Comp( 182,    8, "logout:logout")

    # --- magic_spellbook (218) ---
    magic_spellbook_teleport_home_standard             = Comp( 218,    6, "magic_spellbook:teleport_home_standard")
    magic_spellbook_wind_strike                        = Comp( 218,   11, "magic_spellbook:wind_strike")
    magic_spellbook_charge                            = Comp( 218,   71, "magic_spellbook:charge")
    magic_spellbook_cure_me                           = Comp( 218,  118, "magic_spellbook:cure_me")
    magic_spellbook_cure_group                        = Comp( 218,  122, "magic_spellbook:cure_group")
    magic_spellbook_dream                             = Comp( 218,  130, "magic_spellbook:dream")
    magic_spellbook_magic_imbue                       = Comp( 218,  133, "magic_spellbook:magic_imbue")
    magic_spellbook_vengeance                         = Comp( 218,  147, "magic_spellbook:vengeance")
    magic_spellbook_heal_group                        = Comp( 218,  148, "magic_spellbook:heal_group")
    magic_spellbook_mark_of_darkness                 = Comp( 218,  175, "magic_spellbook:mark_of_darkness")
    magic_spellbook_ward_of_arceuus                   = Comp( 218,  179, "magic_spellbook:ward_of_arceuus")
    magic_spellbook_lesser_corruption                 = Comp( 218,  180, "magic_spellbook:lesser_corruption")
    magic_spellbook_greater_corruption                = Comp( 218,  181, "magic_spellbook:greater_corruption")
    magic_spellbook_demonic_offering                  = Comp( 218,  182, "magic_spellbook:demonic_offering")
    magic_spellbook_sinister_offering                 = Comp( 218,  183, "magic_spellbook:sinister_offering")
    magic_spellbook_degrime                           = Comp( 218,  184, "magic_spellbook:degrime")
    magic_spellbook_shadow_veil                       = Comp( 218,  185, "magic_spellbook:shadow_veil")
    magic_spellbook_vile_vigour                       = Comp( 218,  186, "magic_spellbook:vile_vigour")
    magic_spellbook_death_charge                      = Comp( 218,  188, "magic_spellbook:death_charge")
    magic_spellbook_filtermenu                         = Comp( 218,  206, "magic_spellbook:filtermenu")

    # --- music (239) ---
    music_now_playing_text                             = Comp( 239,    4, "music:now_playing_text")
    music_jukebox                                      = Comp( 239,   11, "music:jukebox")
    music_area                                         = Comp( 239,   14, "music:area")
    music_shuffle                                      = Comp( 239,   15, "music:shuffle")
    music_single                                       = Comp( 239,   16, "music:single")
    music_skip                                         = Comp( 239,   17, "music:skip")
    music_playlist                                     = Comp( 239,   18, "music:playlist")

    # --- orbs (160) ---
    orbs_xp_drops                                      = Comp( 160,    6, "orbs:xp_drops")
    orbs_prayerbutton                                  = Comp( 160,   20, "orbs:prayerbutton")
    orbs_runbutton                                     = Comp( 160,   28, "orbs:runbutton")
    orbs_specbutton                                    = Comp( 160,   36, "orbs:specbutton")
    # World map orb. orbs.if3 gives it `events=30` (Op1|Op2|Op3|Op4), so
    # all four ops are authorised by the cache — no IF_SETEVENTS needed.
    # op1 contextual (Gauntlet/Castle Drakan), op2 Floating, op3
    # Fullscreen, op4 Minimise/Restore Minimap.
    orbs_worldmap                                      = Comp( 160,   55, "orbs:worldmap")

    # --- orbs_nomap (895) --- minimap-minimised variant of 160
    orbs_nomap_worldmap                                = Comp( 895,   53, "orbs_nomap:worldmap")

    # --- worldmap (595) ---
    # 595:0 carries onload=worldmap_init(...) in the cache, so the whole
    # map builds itself client-side on open. These three are the only
    # server-visible ops on the interface; all carry `events=` already.
    worldmap_esckey                                    = Comp( 595,    4, "worldmap:esckey")
    worldmap_key_toggle                                = Comp( 595,   24, "worldmap:key_toggle")
    worldmap_close                                     = Comp( 595,   38, "worldmap:close")

    # --- prayerbook (541) ---
    prayerbook_filtermenu                              = Comp( 541,   42, "prayerbook:filtermenu")

    # --- quickprayer (77) ---
    quickprayer_buttons                                = Comp(  77,    4, "quickprayer:buttons")
    quickprayer_close                                  = Comp(  77,    5, "quickprayer:close")

    # --- settings (134) ---
    settings_close                                     = Comp( 134,    4, "settings:close")

    # --- settings_side (116) ---
    settings_side_skull_prevention                     = Comp( 116,    5, "settings_side:skull_prevention")
    settings_side_brightness_bobble_container          = Comp( 116,   23, "settings_side:brightness_bobble_container")
    settings_side_display_dynamic_setting_2            = Comp( 116,   28, "settings_side:display_dynamic_setting_2")
    settings_side_acceptaid                            = Comp( 116,   29, "settings_side:acceptaid")
    settings_side_runmode                              = Comp( 116,   30, "settings_side:runmode")
    settings_side_houseoptions                         = Comp( 116,   31, "settings_side:houseoptions")
    settings_side_settings_open                        = Comp( 116,   32, "settings_side:settings_open")
    settings_side_bondoptions                          = Comp( 116,   33, "settings_side:bondoptions")
    settings_side_attack_priority_player_buttons       = Comp( 116,   38, "settings_side:attack_priority_player_buttons")
    settings_side_attack_priority_npc_buttons          = Comp( 116,   39, "settings_side:attack_priority_npc_buttons")
    settings_side_display_dynamic_setting_1_buttons    = Comp( 116,   40, "settings_side:display_dynamic_setting_1_buttons")
    settings_side_zoom_toggle                          = Comp( 116,   43, "settings_side:zoom_toggle")
    settings_side_settings_tab                         = Comp( 116,   58, "settings_side:settings_tab")
    settings_side_audio_tab                            = Comp( 116,   66, "settings_side:audio_tab")
    settings_side_display_tab                          = Comp( 116,   67, "settings_side:display_tab")
    settings_side_master_bobble_container              = Comp( 116,   94, "settings_side:master_bobble_container")
    settings_side_master_icon                          = Comp( 116,   96, "settings_side:master_icon")
    settings_side_music_bobble_container               = Comp( 116,  108, "settings_side:music_bobble_container")
    settings_side_music_icon                           = Comp( 116,  110, "settings_side:music_icon")
    settings_side_sound_bobble_container               = Comp( 116,  122, "settings_side:sound_bobble_container")
    settings_side_sound_icon                           = Comp( 116,  124, "settings_side:sound_icon")
    settings_side_areasounds_bobble_container          = Comp( 116,  136, "settings_side:areasounds_bobble_container")
    settings_side_areasound_icon                       = Comp( 116,  138, "settings_side:areasound_icon")

    # --- side_journal (629) ---
    side_journal_summary_list                          = Comp( 629,    2, "side_journal:summary_list")
    side_journal_quest_list                            = Comp( 629,   10, "side_journal:quest_list")
    side_journal_task_list                             = Comp( 629,   18, "side_journal:task_list")
    side_journal_tab_container                         = Comp( 629,   43, "side_journal:tab_container")

    # --- skill_guide_v2 (860) ---
    skill_guide_v2_close                               = Comp( 860,    4, "skill_guide_v2:close")

    # --- stats (320) ---
    stats_attack                                       = Comp( 320,    1, "stats:attack")
    stats_strength                                     = Comp( 320,    2, "stats:strength")
    stats_defence                                      = Comp( 320,    3, "stats:defence")
    stats_ranged                                       = Comp( 320,    4, "stats:ranged")
    stats_prayer                                       = Comp( 320,    5, "stats:prayer")
    stats_magic                                        = Comp( 320,    6, "stats:magic")
    stats_runecraft                                    = Comp( 320,    7, "stats:runecraft")
    stats_construction                                 = Comp( 320,    8, "stats:construction")
    stats_hitpoints                                    = Comp( 320,    9, "stats:hitpoints")
    stats_agility                                      = Comp( 320,   10, "stats:agility")
    stats_herblore                                     = Comp( 320,   11, "stats:herblore")
    stats_thieving                                     = Comp( 320,   12, "stats:thieving")
    stats_crafting                                     = Comp( 320,   13, "stats:crafting")
    stats_fletching                                    = Comp( 320,   14, "stats:fletching")
    stats_slayer                                       = Comp( 320,   15, "stats:slayer")
    stats_hunter                                       = Comp( 320,   16, "stats:hunter")
    stats_mining                                       = Comp( 320,   17, "stats:mining")
    stats_smithing                                     = Comp( 320,   18, "stats:smithing")
    stats_fishing                                      = Comp( 320,   19, "stats:fishing")
    stats_cooking                                      = Comp( 320,   20, "stats:cooking")
    stats_firemaking                                   = Comp( 320,   21, "stats:firemaking")
    stats_woodcutting                                  = Comp( 320,   22, "stats:woodcutting")
    stats_farming                                      = Comp( 320,   23, "stats:farming")
    stats_sailing                                      = Comp( 320,   24, "stats:sailing")

    # --- toa_lobby (773) ---
    toa_lobby_names                                    = Comp( 773,    5, "toa_lobby:names")

    # --- toa_partydetails (774) ---
    toa_partydetails_pausebuttons                      = Comp( 774,    1, "toa_partydetails:pausebuttons")
    toa_partydetails_presets_button_click              = Comp( 774,   98, "toa_partydetails:presets_button_click")

    # --- toa_partylist (772) ---
    toa_partylist_contents                             = Comp( 772,    1, "toa_partylist:contents")
    toa_partylist_list                                 = Comp( 772,   16, "toa_partylist:list")

    # --- toplevel_osrs_stretch (161) ---
    toplevel_osrs_stretch_overlay_atmosphere            = Comp( 161,    1, "toplevel_osrs_stretch:overlay_atmosphere")
    toplevel_osrs_stretch_overlay_hud                  = Comp( 161,    8, "toplevel_osrs_stretch:overlay_hud")
    toplevel_osrs_stretch_xp_drops                     = Comp( 161,    9, "toplevel_osrs_stretch:xp_drops")
    toplevel_osrs_stretch_mainmodal                    = Comp( 161,   16, "toplevel_osrs_stretch:mainmodal")
    toplevel_osrs_stretch_floater                      = Comp( 161,   18, "toplevel_osrs_stretch:floater")
    toplevel_osrs_stretch_orbs                         = Comp( 161,   33, "toplevel_osrs_stretch:orbs")
    toplevel_osrs_stretch_popout                       = Comp( 161,   35, "toplevel_osrs_stretch:popout")
    toplevel_osrs_stretch_stone7                       = Comp( 161,   43, "toplevel_osrs_stretch:stone7")
    toplevel_osrs_stretch_stone8                       = Comp( 161,   44, "toplevel_osrs_stretch:stone8")
    toplevel_osrs_stretch_stone9                       = Comp( 161,   45, "toplevel_osrs_stretch:stone9")
    toplevel_osrs_stretch_stone10                      = Comp( 161,   46, "toplevel_osrs_stretch:stone10")
    toplevel_osrs_stretch_stone11                      = Comp( 161,   47, "toplevel_osrs_stretch:stone11")
    toplevel_osrs_stretch_stone12                      = Comp( 161,   48, "toplevel_osrs_stretch:stone12")
    toplevel_osrs_stretch_stone13                      = Comp( 161,   49, "toplevel_osrs_stretch:stone13")
    toplevel_osrs_stretch_stone0                       = Comp( 161,   59, "toplevel_osrs_stretch:stone0")
    toplevel_osrs_stretch_stone1                       = Comp( 161,   60, "toplevel_osrs_stretch:stone1")
    toplevel_osrs_stretch_stone2                       = Comp( 161,   61, "toplevel_osrs_stretch:stone2")
    toplevel_osrs_stretch_stone3                       = Comp( 161,   62, "toplevel_osrs_stretch:stone3")
    toplevel_osrs_stretch_stone4                       = Comp( 161,   63, "toplevel_osrs_stretch:stone4")
    toplevel_osrs_stretch_stone5                       = Comp( 161,   64, "toplevel_osrs_stretch:stone5")
    toplevel_osrs_stretch_stone6                       = Comp( 161,   65, "toplevel_osrs_stretch:stone6")
    toplevel_osrs_stretch_sidemodal                    = Comp( 161,   74, "toplevel_osrs_stretch:sidemodal")
    toplevel_osrs_stretch_side0                        = Comp( 161,   76, "toplevel_osrs_stretch:side0")
    toplevel_osrs_stretch_side1                        = Comp( 161,   77, "toplevel_osrs_stretch:side1")
    toplevel_osrs_stretch_side2                        = Comp( 161,   78, "toplevel_osrs_stretch:side2")
    toplevel_osrs_stretch_side3                        = Comp( 161,   79, "toplevel_osrs_stretch:side3")
    toplevel_osrs_stretch_side4                        = Comp( 161,   80, "toplevel_osrs_stretch:side4")
    toplevel_osrs_stretch_side5                        = Comp( 161,   81, "toplevel_osrs_stretch:side5")
    toplevel_osrs_stretch_side6                        = Comp( 161,   82, "toplevel_osrs_stretch:side6")
    toplevel_osrs_stretch_side7                        = Comp( 161,   83, "toplevel_osrs_stretch:side7")
    toplevel_osrs_stretch_side8                        = Comp( 161,   84, "toplevel_osrs_stretch:side8")
    toplevel_osrs_stretch_side9                        = Comp( 161,   85, "toplevel_osrs_stretch:side9")
    toplevel_osrs_stretch_side10                       = Comp( 161,   86, "toplevel_osrs_stretch:side10")
    toplevel_osrs_stretch_side11                       = Comp( 161,   87, "toplevel_osrs_stretch:side11")
    toplevel_osrs_stretch_side12                       = Comp( 161,   88, "toplevel_osrs_stretch:side12")
    toplevel_osrs_stretch_side13                       = Comp( 161,   89, "toplevel_osrs_stretch:side13")
    toplevel_osrs_stretch_pm_container                 = Comp( 161,   93, "toplevel_osrs_stretch:pm_container")
    toplevel_osrs_stretch_chat_container               = Comp( 161,   96, "toplevel_osrs_stretch:chat_container")

    # --- worldswitcher (69) ---
    worldswitcher_close                                = Comp(  69,    5, "worldswitcher:close")
    worldswitcher_logout                               = Comp(  69,   25, "worldswitcher:logout")

    # --- wornitems (387) ---
    wornitems_equipment                                = Comp( 387,    1, "wornitems:equipment")
    wornitems_pricechecker                             = Comp( 387,    3, "wornitems:pricechecker")
    wornitems_deathkeep                                = Comp( 387,    5, "wornitems:deathkeep")
    wornitems_call_follower                            = Comp( 387,    7, "wornitems:call_follower")
    wornitems_extra_ammo_slot                          = Comp( 387,   30, "wornitems:extra_ammo_slot")

    # --- xpdrops_setup (137) ---
    xpdrops_setup_cancel                               = Comp( 137,   45, "xpdrops_setup:cancel")
    xpdrops_setup_save                                 = Comp( 137,   46, "xpdrops_setup:save")

    # bankmain
    bankmain_bank_tut = Comp(interfaces.bankmain, 4, "bankmain:bank_tut")
    bankmain_capacity_layer = Comp(interfaces.bankmain, 7, "bankmain:capacity_layer")
    bankmain_capacity = Comp(interfaces.bankmain, 8, "bankmain:capacity")
    bankmain_tabs = Comp(interfaces.bankmain, 10, "bankmain:tabs")
    bankmain_items = Comp(interfaces.bankmain, 12, "bankmain:items")
    bankmain_swap_insert = Comp(interfaces.bankmain, 23, "bankmain:swap_insert")
    bankmain_note = Comp(interfaces.bankmain, 25, "bankmain:note")
    bankmain_quantity1 = Comp(interfaces.bankmain, 29, "bankmain:quantity1")
    bankmain_quantity5 = Comp(interfaces.bankmain, 31, "bankmain:quantity5")
    bankmain_quantity10 = Comp(interfaces.bankmain, 33, "bankmain:quantity10")
    bankmain_quantityx = Comp(interfaces.bankmain, 35, "bankmain:quantityx")
    bankmain_quantityall = Comp(interfaces.bankmain, 37, "bankmain:quantityall")
    bankmain_placeholder = Comp(interfaces.bankmain, 40, "bankmain:placeholder")
    bankmain_search = Comp(interfaces.bankmain, 42, "bankmain:search")
    bankmain_depositinv = Comp(interfaces.bankmain, 47, "bankmain:depositinv")
    bankmain_depositworn = Comp(interfaces.bankmain, 49, "bankmain:depositworn")
    bankmain_popup_button_out = Comp(interfaces.bankmain, 52, "bankmain:popup_button_out")
    bankmain_incinerator_confirm = Comp(interfaces.bankmain, 55, "bankmain:incinerator_confirm")
    bankmain_wornslot0 = Comp(interfaces.bankmain, 68, "bankmain:wornslot0")
    bankmain_wornslot1 = Comp(interfaces.bankmain, 69, "bankmain:wornslot1")
    bankmain_wornslot2 = Comp(interfaces.bankmain, 70, "bankmain:wornslot2")
    bankmain_wornslot3 = Comp(interfaces.bankmain, 71, "bankmain:wornslot3")
    bankmain_wornslot4 = Comp(interfaces.bankmain, 72, "bankmain:wornslot4")
    bankmain_wornslot5 = Comp(interfaces.bankmain, 73, "bankmain:wornslot5")
    bankmain_wornslot7 = Comp(interfaces.bankmain, 74, "bankmain:wornslot7")
    bankmain_wornslot9 = Comp(interfaces.bankmain, 75, "bankmain:wornslot9")
    bankmain_wornslot10 = Comp(interfaces.bankmain, 76, "bankmain:wornslot10")
    bankmain_wornslot12 = Comp(interfaces.bankmain, 77, "bankmain:wornslot12")
    bankmain_wornslot13 = Comp(interfaces.bankmain, 78, "bankmain:wornslot13")
    bankmain_stabatt = Comp(interfaces.bankmain, 82, "bankmain:stabatt")
    bankmain_slashatt = Comp(interfaces.bankmain, 83, "bankmain:slashatt")
    bankmain_crushatt = Comp(interfaces.bankmain, 84, "bankmain:crushatt")
    bankmain_magicatt = Comp(interfaces.bankmain, 85, "bankmain:magicatt")
    bankmain_rangeatt = Comp(interfaces.bankmain, 86, "bankmain:rangeatt")
    bankmain_stabdef = Comp(interfaces.bankmain, 88, "bankmain:stabdef")
    bankmain_slashdef = Comp(interfaces.bankmain, 89, "bankmain:slashdef")
    bankmain_crushdef = Comp(interfaces.bankmain, 90, "bankmain:crushdef")
    bankmain_magicdef = Comp(interfaces.bankmain, 91, "bankmain:magicdef")
    bankmain_rangedef = Comp(interfaces.bankmain, 92, "bankmain:rangedef")
    bankmain_meleestrength = Comp(interfaces.bankmain, 94, "bankmain:meleestrength")
    bankmain_rangestrength = Comp(interfaces.bankmain, 95, "bankmain:rangestrength")
    bankmain_magicdamage = Comp(interfaces.bankmain, 96, "bankmain:magicdamage")
    bankmain_prayer = Comp(interfaces.bankmain, 97, "bankmain:prayer")
    bankmain_typemultiplier = Comp(interfaces.bankmain, 99, "bankmain:typemultiplier")
    bankmain_slayermultiplier = Comp(interfaces.bankmain, 100, "bankmain:slayermultiplier")
    bankmain_bank_highlight = Comp(interfaces.bankmain, 108, "bankmain:bank_highlight")
    bankmain_popup = Comp(interfaces.bankmain, 109, "bankmain:popup")
    bankmain_tooltip = Comp(interfaces.bankmain, 111, "bankmain:tooltip")
    bankmain_attackspeedbase = Comp(interfaces.bankmain, 116, "bankmain:attackspeedbase")
    bankmain_attackspeedactual = Comp(interfaces.bankmain, 117, "bankmain:attackspeedactual")
    bankmain_extra_quiver_ammo = Comp(interfaces.bankmain, 119, "bankmain:extra_quiver_ammo")
    bankmain_popup_button_in = Comp(interfaces.bankmain, 124, "bankmain:popup_button_in")
    bankmain_gim_storage = Comp(interfaces.bankmain, 125, "bankmain:gim_storage")
    bankmain_potionstore_button = Comp(interfaces.bankmain, 126, "bankmain:potionstore_button")
    bankmain_incinerator_toggle = Comp(interfaces.bankmain, 130, "bankmain:incinerator_toggle")
    bankmain_banktut_toggle = Comp(interfaces.bankmain, 131, "bankmain:banktut_toggle")
    bankmain_sideops_toggle = Comp(interfaces.bankmain, 132, "bankmain:sideops_toggle")
    bankmain_bankops_toggle = Comp(interfaces.bankmain, 133, "bankmain:bankops_toggle")
    bankmain_depositinv_toggle = Comp(interfaces.bankmain, 134, "bankmain:depositinv_toggle")
    bankmain_depositworn_toggle = Comp(interfaces.bankmain, 135, "bankmain:depositworn_toggle")
    bankmain_depositcontainers_toggle = Comp(interfaces.bankmain, 136, "bankmain:depositcontainers_toggle")
    bankmain_popup_tab_forgetpos = Comp(interfaces.bankmain, 137, "bankmain:popup_tab_forgetpos")
    bankmain_depositpotion_toggle = Comp(interfaces.bankmain, 138, "bankmain:depositpotion_toggle")
    bankmain_chuggingbarrel_toggle = Comp(interfaces.bankmain, 139, "bankmain:chuggingbarrel_toggle")
    bankmain_release_placeholders = Comp(interfaces.bankmain, 140, "bankmain:release_placeholders")
    bankmain_locks = Comp(interfaces.bankmain, 141, "bankmain:locks")
    bankmain_bank_filler_1 = Comp(interfaces.bankmain, 143, "bankmain:bank_filler_1")
    bankmain_bank_filler_10 = Comp(interfaces.bankmain, 145, "bankmain:bank_filler_10")
    bankmain_bank_filler_50 = Comp(interfaces.bankmain, 147, "bankmain:bank_filler_50")
    bankmain_bank_filler_x = Comp(interfaces.bankmain, 149, "bankmain:bank_filler_x")
    bankmain_bank_filler_all = Comp(interfaces.bankmain, 151, "bankmain:bank_filler_all")
    bankmain_bank_filler_confirm = Comp(interfaces.bankmain, 153, "bankmain:bank_filler_confirm")

    # bankside
    bankside_items = Comp(interfaces.bankside, 3, "bankside:items")
    bankside_wornops = Comp(interfaces.bankside, 4, "bankside:wornops")
    bankside_lootingbag_container = Comp(interfaces.bankside, 5, "bankside:lootingbag_container")
    bankside_lootingbag_bankall = Comp(interfaces.bankside, 6, "bankside:lootingbag_bankall")
    bankside_lootingbag_dismiss = Comp(interfaces.bankside, 8, "bankside:lootingbag_dismiss")
    bankside_lootingbag_items = Comp(interfaces.bankside, 11, "bankside:lootingbag_items")
    bankside_bankside_highlight = Comp(interfaces.bankside, 58, "bankside:bankside_highlight")

    # telenexus_teleport
    telenexus_teleport_rows1 = Comp(interfaces.telenexus_teleport, 13, "telenexus_teleport:rows1")
    telenexus_teleport_rows2 = Comp(interfaces.telenexus_teleport, 17, "telenexus_teleport:rows2")

    # telenexus
    telenexus_click_layer = Comp(interfaces.telenexus, 14, "telenexus:click_layer")
    telenexus_non_slotted_list = Comp(interfaces.telenexus, 27, "telenexus:non_slotted_list")
    telenexus_slotted_list = Comp(interfaces.telenexus, 44, "telenexus:slotted_list")

    # tournament_supplies
    tournament_supplies_list = Comp(interfaces.tournament_supplies, 4, "tournament_supplies:list")
    tournament_supplies_loadout_name = Comp(interfaces.tournament_supplies, 8, "tournament_supplies:loadout_name")
    tournament_supplies_inv = Comp(interfaces.tournament_supplies, 9, "tournament_supplies:inv")
    tournament_supplies_catalogue_list = Comp(interfaces.tournament_supplies, 31, "tournament_supplies:catalogue_list")
    tournament_supplies_catalogue_scrollbar = Comp(interfaces.tournament_supplies, 32, "tournament_supplies:catalogue_scrollbar")
    tournament_supplies_loadout_apply = Comp(interfaces.tournament_supplies, 33, "tournament_supplies:loadout_apply")

    # settings
    settings_searchbar_image = Comp(interfaces.all_settings, 11, "settings:searchbar_image")
    settings_settings_clickzone = Comp(interfaces.all_settings, 20, "settings:settings_clickzone")
    settings_categories_clickzone = Comp(interfaces.all_settings, 24, "settings:categories_clickzone")
    settings_dropdown_close = Comp(interfaces.all_settings, 26, "settings:dropdown_close")
    settings_dropdown_buttons = Comp(interfaces.all_settings, 29, "settings:dropdown_buttons")

    # toplevel_osrs_stretch
    toplevel_osrs_stretch_notifications = Comp(interfaces.toplevel_osrs_stretch, 13, "toplevel_osrs_stretch:notifications")

    # fade_overlay
    fade_overlay_message = Comp(interfaces.fade_overlay, 4, "fade_overlay:message")

    # bank_depositbox
    bank_depositbox_slot0 = Comp(interfaces.bank_depositbox, 10, "bank_depositbox:slot0")
    bank_depositbox_slot1 = Comp(interfaces.bank_depositbox, 11, "bank_depositbox:slot1")
    bank_depositbox_slot2 = Comp(interfaces.bank_depositbox, 12, "bank_depositbox:slot2")
    bank_depositbox_slot3 = Comp(interfaces.bank_depositbox, 13, "bank_depositbox:slot3")
    bank_depositbox_slot4 = Comp(interfaces.bank_depositbox, 14, "bank_depositbox:slot4")
    bank_depositbox_slot5 = Comp(interfaces.bank_depositbox, 15, "bank_depositbox:slot5")
    bank_depositbox_slot7 = Comp(interfaces.bank_depositbox, 16, "bank_depositbox:slot7")
    bank_depositbox_slot9 = Comp(interfaces.bank_depositbox, 17, "bank_depositbox:slot9")
    bank_depositbox_slot10 = Comp(interfaces.bank_depositbox, 18, "bank_depositbox:slot10")
    bank_depositbox_slot12 = Comp(interfaces.bank_depositbox, 19, "bank_depositbox:slot12")
    bank_depositbox_slot13 = Comp(interfaces.bank_depositbox, 20, "bank_depositbox:slot13")
    bank_depositbox_extra_quiver_ammo = Comp(interfaces.bank_depositbox, 23, "bank_depositbox:extra_quiver_ammo")
    bank_depositbox_inventory = Comp(interfaces.bank_depositbox, 24, "bank_depositbox:inventory")
    bank_depositbox_deposit_worn = Comp(interfaces.bank_depositbox, 30, "bank_depositbox:deposit_worn")
    bank_depositbox_deposit_inv = Comp(interfaces.bank_depositbox, 31, "bank_depositbox:deposit_inv")
    bank_depositbox_lock_menu = Comp(interfaces.bank_depositbox, 34, "bank_depositbox:lock_menu")
    bank_depositbox_1 = Comp(interfaces.bank_depositbox, 35, "bank_depositbox:1")
    bank_depositbox_5 = Comp(interfaces.bank_depositbox, 36, "bank_depositbox:5")
    bank_depositbox_10 = Comp(interfaces.bank_depositbox, 37, "bank_depositbox:10")
    bank_depositbox_x = Comp(interfaces.bank_depositbox, 38, "bank_depositbox:x")
    bank_depositbox_all = Comp(interfaces.bank_depositbox, 39, "bank_depositbox:all")
    bank_depositbox_popup = Comp(interfaces.bank_depositbox, 40, "bank_depositbox:popup")
    bank_depositbox_depositworn_toggle = Comp(interfaces.bank_depositbox, 42, "bank_depositbox:depositworn_toggle")

    # objectbox
    objectbox_item = Comp(interfaces.objectbox, 1, "objectbox:item")
    objectbox_text = Comp(interfaces.objectbox, 2, "objectbox:text")

    # chat_left
    chat_left_head = Comp(interfaces.chat_left, 2, "chat_left:head")
    chat_left_name = Comp(interfaces.chat_left, 4, "chat_left:name")
    chat_left_continue = Comp(interfaces.chat_left, 5, "chat_left:continue")
    chat_left_text = Comp(interfaces.chat_left, 6, "chat_left:text")

    chat_right_head = Comp(interfaces.chat_right, 2, "chat_right:head")
    chat_right_name = Comp(interfaces.chat_right, 4, "chat_right:name")
    chat_right_continue = Comp(interfaces.chat_right, 5, "chat_right:continue")
    chat_right_text = Comp(interfaces.chat_right, 6, "chat_right:text")

    # Fairy ring control and travel log
    fairyrings_confirm = Comp(interfaces.fairyrings, 26, "fairyrings:confirm")
    fairyrings_log_fave_1 = Comp(interfaces.fairyrings_log, 141, "fairyrings_log:fave_1")
    fairyrings_log_fave_2 = Comp(interfaces.fairyrings_log, 142, "fairyrings_log:fave_2")
    fairyrings_log_fave_3 = Comp(interfaces.fairyrings_log, 143, "fairyrings_log:fave_3")
    fairyrings_log_fave_4 = Comp(interfaces.fairyrings_log, 144, "fairyrings_log:fave_4")
    fairyrings_log_fave_5 = Comp(interfaces.fairyrings_log, 145, "fairyrings_log:fave_5")
    fairyrings_log_fave_6 = Comp(interfaces.fairyrings_log, 146, "fairyrings_log:fave_6")
    fairyrings_log_fave_7 = Comp(interfaces.fairyrings_log, 147, "fairyrings_log:fave_7")
    fairyrings_log_fave_8 = Comp(interfaces.fairyrings_log, 148, "fairyrings_log:fave_8")
    fairyrings_log_fave_9 = Comp(interfaces.fairyrings_log, 149, "fairyrings_log:fave_9")
    fairyrings_log_fave_10 = Comp(interfaces.fairyrings_log, 150, "fairyrings_log:fave_10")
    fairyrings_log_fave_code_1 = Comp(interfaces.fairyrings_log, 151, "fairyrings_log:fave_code_1")
    fairyrings_log_fave_code_2 = Comp(interfaces.fairyrings_log, 152, "fairyrings_log:fave_code_2")
    fairyrings_log_fave_code_3 = Comp(interfaces.fairyrings_log, 153, "fairyrings_log:fave_code_3")
    fairyrings_log_fave_code_4 = Comp(interfaces.fairyrings_log, 154, "fairyrings_log:fave_code_4")
    fairyrings_log_fave_code_5 = Comp(interfaces.fairyrings_log, 155, "fairyrings_log:fave_code_5")
    fairyrings_log_fave_code_6 = Comp(interfaces.fairyrings_log, 156, "fairyrings_log:fave_code_6")
    fairyrings_log_fave_code_7 = Comp(interfaces.fairyrings_log, 157, "fairyrings_log:fave_code_7")
    fairyrings_log_fave_code_8 = Comp(interfaces.fairyrings_log, 158, "fairyrings_log:fave_code_8")
    fairyrings_log_fave_code_9 = Comp(interfaces.fairyrings_log, 159, "fairyrings_log:fave_code_9")
    fairyrings_log_fave_code_10 = Comp(interfaces.fairyrings_log, 160, "fairyrings_log:fave_code_10")
    fairyrings_log_fave_icon_1 = Comp(interfaces.fairyrings_log, 161, "fairyrings_log:fave_icon_1")
    fairyrings_log_fave_icon_2 = Comp(interfaces.fairyrings_log, 162, "fairyrings_log:fave_icon_2")
    fairyrings_log_fave_icon_3 = Comp(interfaces.fairyrings_log, 163, "fairyrings_log:fave_icon_3")
    fairyrings_log_fave_icon_4 = Comp(interfaces.fairyrings_log, 164, "fairyrings_log:fave_icon_4")
    fairyrings_log_fave_icon_5 = Comp(interfaces.fairyrings_log, 165, "fairyrings_log:fave_icon_5")
    fairyrings_log_fave_icon_6 = Comp(interfaces.fairyrings_log, 167, "fairyrings_log:fave_icon_6")
    fairyrings_log_fave_icon_7 = Comp(interfaces.fairyrings_log, 168, "fairyrings_log:fave_icon_7")
    fairyrings_log_fave_icon_8 = Comp(interfaces.fairyrings_log, 169, "fairyrings_log:fave_icon_8")
    fairyrings_log_fave_icon_9 = Comp(interfaces.fairyrings_log, 170, "fairyrings_log:fave_icon_9")
    fairyrings_log_fave_icon_10 = Comp(interfaces.fairyrings_log, 171, "fairyrings_log:fave_icon_10")

    # skillmulti
    skillmulti_a = Comp(interfaces.skillmulti, 15, "skillmulti:a")
    skillmulti_b = Comp(interfaces.skillmulti, 16, "skillmulti:b")
    skillmulti_c = Comp(interfaces.skillmulti, 17, "skillmulti:c")
    skillmulti_d = Comp(interfaces.skillmulti, 18, "skillmulti:d")
    skillmulti_e = Comp(interfaces.skillmulti, 19, "skillmulti:e")
    skillmulti_f = Comp(interfaces.skillmulti, 20, "skillmulti:f")
    skillmulti_g = Comp(interfaces.skillmulti, 21, "skillmulti:g")
    skillmulti_h = Comp(interfaces.skillmulti, 22, "skillmulti:h")
    skillmulti_i = Comp(interfaces.skillmulti, 23, "skillmulti:i")
    skillmulti_j = Comp(interfaces.skillmulti, 24, "skillmulti:j")
    skillmulti_k = Comp(interfaces.skillmulti, 25, "skillmulti:k")
    skillmulti_l = Comp(interfaces.skillmulti, 26, "skillmulti:l")
    skillmulti_m = Comp(interfaces.skillmulti, 27, "skillmulti:m")
    skillmulti_n = Comp(interfaces.skillmulti, 28, "skillmulti:n")
    skillmulti_o = Comp(interfaces.skillmulti, 29, "skillmulti:o")
    skillmulti_p = Comp(interfaces.skillmulti, 30, "skillmulti:p")
    skillmulti_q = Comp(interfaces.skillmulti, 31, "skillmulti:q")
    skillmulti_r = Comp(interfaces.skillmulti, 32, "skillmulti:r")

    # shopmain
    shopmain_items = Comp(interfaces.shopmain, 16, "shopmain:items")

    # shopside
    shopside_items = Comp(interfaces.shopside, 0, "shopside:items")

    # hpbar_hud
    hpbar_hud_container = Comp(interfaces.hpbar_hud, 1, "hpbar_hud:container")
    hpbar_hud_hp = Comp(interfaces.hpbar_hud, 5, "hpbar_hud:hp")

    # screenhighlight
    screenhighlight_pausebutton = Comp(interfaces.screenhighlight, 9, "screenhighlight:pausebutton")
    screenhighlight_continue = Comp(interfaces.screenhighlight, 31, "screenhighlight:continue")
    screenhighlight_previous = Comp(interfaces.screenhighlight, 32, "screenhighlight:previous")

    # shared_bank
    shared_bank_close = Comp(interfaces.shared_bank, 3, "shared_bank:close")
    shared_bank_main_bank = Comp(interfaces.shared_bank, 9, "shared_bank:main_bank")
    shared_bank_items = Comp(interfaces.shared_bank, 10, "shared_bank:items")
    shared_bank_storage_unlocks = Comp(interfaces.shared_bank, 12, "shared_bank:storage_unlocks")
    shared_bank_compress = Comp(interfaces.shared_bank, 14, "shared_bank:compress")
    shared_bank_search = Comp(interfaces.shared_bank, 16, "shared_bank:search")
    shared_bank_depositinv = Comp(interfaces.shared_bank, 18, "shared_bank:depositinv")
    shared_bank_swap_insert = Comp(interfaces.shared_bank, 21, "shared_bank:swap_insert")
    shared_bank_note = Comp(interfaces.shared_bank, 23, "shared_bank:note")
    shared_bank_save_button = Comp(interfaces.shared_bank, 27, "shared_bank:save_button")
    shared_bank_popup = Comp(interfaces.shared_bank, 29, "shared_bank:popup")

    # shared_bank_side
    shared_bank_side_items = Comp(interfaces.shared_bank_side, 0, "shared_bank_side:items")

    # omnishop_side
    omnishop_side_items = Comp(interfaces.omnishop_side, 0, "omnishop_side:items")
    omnishop_side_info_layer = Comp(interfaces.omnishop_side, 1, "omnishop_side:info_layer")

    # bank_side_locks
    bank_side_locks_slots = Comp(interfaces.bank_side_locks, 8, "bank_side_locks:slots")
    bank_side_locks_ignorelocks = Comp(interfaces.bank_side_locks, 10, "bank_side_locks:ignorelocks")
    bank_side_locks_extraoptions = Comp(interfaces.bank_side_locks, 11, "bank_side_locks:extraoptions")

    # sailing_boat_selection
    sailing_boat_selection_boats_click_layer = Comp(interfaces.sailing_boat_selection, 5, "sailing_boat_selection:boats_click_layer")

    # sailing_log
    sailing_log_sailing_menu_frame = Comp(interfaces.sailing_log, 7, "sailing_log:sailing_menu_frame")
    sailing_log_close_button = Comp(interfaces.sailing_log, 8, "sailing_log:close_button")
    sailing_log_tasks_click = Comp(interfaces.sailing_log, 16, "sailing_log:tasks_click")

    # sailing_spyglass
    sailing_spyglass_fade = Comp(interfaces.sailing_spyglass, 4, "sailing_spyglass:fade")

    # sailing_sidepanel
    sailing_sidepanel_switch_button = Comp(interfaces.sailing_sidepanel, 1, "sailing_sidepanel:switch_button")
    sailing_sidepanel_crew_content_clicklayer = Comp(interfaces.sailing_sidepanel, 10, "sailing_sidepanel:crew_content_clicklayer")
    sailing_sidepanel_crew_assignation_clicklayer = Comp(interfaces.sailing_sidepanel, 20, "sailing_sidepanel:crew_assignation_clicklayer")
    sailing_sidepanel_facilities_content_clicklayer = Comp(interfaces.sailing_sidepanel, 25, "sailing_sidepanel:facilities_content_clicklayer")
    sailing_sidepanel_facilities_content_npc_targetlayer = Comp(interfaces.sailing_sidepanel, 26, "sailing_sidepanel:facilities_content_npc_targetlayer")
    sailing_sidepanel_crew_assignation_back_button = Comp(interfaces.sailing_sidepanel, 29, "sailing_sidepanel:crew_assignation_back_button")
    sailing_sidepanel_crew_radio_buttons = Comp(interfaces.sailing_sidepanel, 38, "sailing_sidepanel:crew_radio_buttons")

    # sailing_customisation
    sailing_customisation_facility_click_layer = Comp(interfaces.sailing_customisation, 17, "sailing_customisation:facility_click_layer")

    # port_task_board
    port_task_board_container = Comp(interfaces.port_task_board, 3, "port_task_board:container")
    port_task_board_popup = Comp(interfaces.port_task_board, 5, "port_task_board:popup")

    # sailing_boat_cargohold
    sailing_boat_cargohold_frame = Comp(interfaces.sailing_boat_cargohold, 1, "sailing_boat_cargohold:frame")
    sailing_boat_cargohold_toggle_stacks = Comp(interfaces.sailing_boat_cargohold, 3, "sailing_boat_cargohold:toggle_stacks")
    sailing_boat_cargohold_capacity = Comp(interfaces.sailing_boat_cargohold, 5, "sailing_boat_cargohold:capacity")
    sailing_boat_cargohold_items = Comp(interfaces.sailing_boat_cargohold, 10, "sailing_boat_cargohold:items")
    sailing_boat_cargohold_depositall_cargo = Comp(interfaces.sailing_boat_cargohold, 13, "sailing_boat_cargohold:depositall_cargo")
    sailing_boat_cargohold_depositall_salvage = Comp(interfaces.sailing_boat_cargohold, 14, "sailing_boat_cargohold:depositall_salvage")
    sailing_boat_cargohold_depositall_inventory = Comp(interfaces.sailing_boat_cargohold, 15, "sailing_boat_cargohold:depositall_inventory")
    sailing_boat_cargohold_tools = Comp(interfaces.sailing_boat_cargohold, 18, "sailing_boat_cargohold:tools")

    # sailing_boat_cargohold_side
    sailing_boat_cargohold_side_items = Comp(interfaces.sailing_boat_cargohold_side, 1, "sailing_boat_cargohold_side:items")
    sailing_boat_cargohold_side_dismiss = Comp(interfaces.sailing_boat_cargohold_side, 8, "sailing_boat_cargohold_side:dismiss")

    # silver_crafting
    silver_crafting_make_1 = Comp(interfaces.silver_crafting, 32, "silver_crafting:make_1")
    silver_crafting_make_5 = Comp(interfaces.silver_crafting, 33, "silver_crafting:make_5")
    silver_crafting_make_10 = Comp(interfaces.silver_crafting, 34, "silver_crafting:make_10")
    silver_crafting_make_x = Comp(interfaces.silver_crafting, 35, "silver_crafting:make_x")
    silver_crafting_make_all = Comp(interfaces.silver_crafting, 36, "silver_crafting:make_all")

    # telenexus
    telenexus_list2 = Comp(interfaces.telenexus, 9, "telenexus:list2")
    telenexus_telenexus_donebutton = Comp(interfaces.telenexus, 15, "telenexus:telenexus_donebutton")
    telenexus_scrolling1 = Comp(interfaces.telenexus, 25, "telenexus:scrolling1")
    telenexus_telenexus_confirm = Comp(interfaces.telenexus, 35, "telenexus:telenexus_confirm")
    telenexus_scrolling2 = Comp(interfaces.telenexus, 42, "telenexus:scrolling2")

    # tournament_supplies
    tournament_supplies_slot0 = Comp(interfaces.tournament_supplies, 18, "tournament_supplies:slot0")
    tournament_supplies_slot1 = Comp(interfaces.tournament_supplies, 19, "tournament_supplies:slot1")
    tournament_supplies_slot2 = Comp(interfaces.tournament_supplies, 20, "tournament_supplies:slot2")
    tournament_supplies_slot3 = Comp(interfaces.tournament_supplies, 21, "tournament_supplies:slot3")
    tournament_supplies_slot4 = Comp(interfaces.tournament_supplies, 22, "tournament_supplies:slot4")
    tournament_supplies_slot5 = Comp(interfaces.tournament_supplies, 23, "tournament_supplies:slot5")
    tournament_supplies_slot7 = Comp(interfaces.tournament_supplies, 24, "tournament_supplies:slot7")
    tournament_supplies_slot9 = Comp(interfaces.tournament_supplies, 25, "tournament_supplies:slot9")
    tournament_supplies_slot10 = Comp(interfaces.tournament_supplies, 26, "tournament_supplies:slot10")
    tournament_supplies_slot12 = Comp(interfaces.tournament_supplies, 27, "tournament_supplies:slot12")
    tournament_supplies_slot13 = Comp(interfaces.tournament_supplies, 28, "tournament_supplies:slot13")

    # farming_tools
    farming_tools_items = Comp(interfaces.farming_tools, 2, "farming_tools:items")
    farming_tools_quantity_1 = Comp(interfaces.farming_tools, 4, "farming_tools:quantity_1")
    farming_tools_quantity_5 = Comp(interfaces.farming_tools, 5, "farming_tools:quantity_5")
    farming_tools_quantity_x = Comp(interfaces.farming_tools, 6, "farming_tools:quantity_x")
    farming_tools_quantity_all = Comp(interfaces.farming_tools, 7, "farming_tools:quantity_all")
    farming_tools_deposit_all = Comp(interfaces.farming_tools, 20, "farming_tools:deposit_all")
    farming_tools_depositinv = Comp(interfaces.farming_tools, 21, "farming_tools:depositinv")

    # shopmain
    shopmain_value = Comp(interfaces.shopmain, 5, "shopmain:value")
    shopmain_quantity1 = Comp(interfaces.shopmain, 8, "shopmain:quantity1")
    shopmain_quantity5 = Comp(interfaces.shopmain, 10, "shopmain:quantity5")
    shopmain_quantity10 = Comp(interfaces.shopmain, 12, "shopmain:quantity10")
    shopmain_quantity50 = Comp(interfaces.shopmain, 14, "shopmain:quantity50")
    shopmain_quantityx = Comp(interfaces.shopmain, 2, "shopmain:quantityx")
    shopmain_note_button = Comp(interfaces.shopmain, 17, "shopmain:note_button")

    # welcome_screen
    welcome_screen_esckey = Comp(interfaces.welcome_screen, 3, "welcome_screen:esckey")
    welcome_screen_play = Comp(interfaces.welcome_screen, 72, "welcome_screen:play")
    welcome_screen_banner = Comp(interfaces.welcome_screen, 76, "welcome_screen:banner")

    # ge_collect
    ge_collect_collect_inv = Comp(interfaces.ge_collect, 3, "ge_collect:collect_inv")
    ge_collect_collect_bank = Comp(interfaces.ge_collect, 4, "ge_collect:collect_bank")

    # itemsets_side
    itemsets_side_items = Comp(interfaces.itemsets_side, 0, "itemsets_side:items")

    # crafting_gold
    crafting_gold_make_1 = Comp(interfaces.crafting_gold, 60, "crafting_gold:make_1")
    crafting_gold_make_5 = Comp(interfaces.crafting_gold, 61, "crafting_gold:make_5")
    crafting_gold_make_10 = Comp(interfaces.crafting_gold, 62, "crafting_gold:make_10")
    crafting_gold_make_x = Comp(interfaces.crafting_gold, 63, "crafting_gold:make_x")
    crafting_gold_make_all = Comp(interfaces.crafting_gold, 64, "crafting_gold:make_all")

    # itemsets
    itemsets_itemlist = Comp(interfaces.itemsets, 2, "itemsets:itemlist")

    # ge_offers
    ge_offers_history = Comp(interfaces.ge_offers, 3, "ge_offers:history")
    ge_offers_back = Comp(interfaces.ge_offers, 4, "ge_offers:back")
    ge_offers_setup_fee = Comp(interfaces.ge_offers, 29, "ge_offers:setup_fee")
    ge_offers_setup_confirm = Comp(interfaces.ge_offers, 30, "ge_offers:setup_confirm")

    # ge_offers_side
    ge_offers_side_items = Comp(interfaces.ge_offers_side, 0, "ge_offers_side:items")

    # Components granted operations at gameframe startup.
    settings_side_display_dynamic_setting_2_buttons = Comp(interfaces.settings_side, 41, "settings_side:display_dynamic_setting_2_buttons")
    questlist_list = Comp(interfaces.questlist, 7, "questlist:list")
    chatbox_chat_achievement_click = Comp(interfaces.chatbox, 35, "chatbox:chat_achievement_click")
    popout_buttons = Comp(interfaces.popout, 6, "popout:buttons")
    ehc_worldhop_buttons = Comp(interfaces.ehc_worldhop, 1, "ehc_worldhop:buttons")
    settings_settings_content = Comp(interfaces.all_settings, 19, "settings:settings_content")
    settings_settings_sliderclickzone = Comp(interfaces.all_settings, 22, "settings:settings_sliderclickzone")


# ---------------------------------------------------------------------------
# Gameframe component targets
# ---------------------------------------------------------------------------

# Per-frame component targets, read from osrs-dumps symbols/component.sym
# (rev 239) and cross-checked against rsmod StandardOverlays.move.
#
# Child ids are NOT related by any offset between frames: chat_container is
# 96 on 161 but 93 on 164, where 96 is side_container. Translating by offset,
# or by reusing one frame's ids on another, puts overlays in the wrong slot.
# Each frame is therefore written out in full.
#
# The 33 names are rsmod's StandardOverlays.move set. rsmod's cache calls the
# last one ehc_listener; rev-239 component.sym calls it tli_listener, which is
# the name refs.verify() checks against.
FRAME_TARGETS = {
    interfaces.toplevel_fixed: {   # toplevel (Fixed)
        "chat_container":         11,
        "mainmodal":              41,
        "maincrm":                42,
        "overlay_atmosphere":     27,
        "overlay_hud":            33,
        "sidemodal":              79,
        "stone0":                 64,
        "side0":                  81,
        "side1":                  82,
        "side2":                  83,
        "side3":                  84,
        "side4":                  85,
        "side5":                  86,
        "side6":                  87,
        "side7":                  88,
        "side8":                  89,
        "side9":                  90,
        "side10":                 91,
        "side11":                 92,
        "side12":                 93,
        "side13":                 94,
        "sidecrm":                95,
        "pvp_icons":              29,
        "pm_container":           36,
        "orbs":                   25,
        "xp_drops":               34,
        "zeah":                   35,
        "floater":                43,
        "buff_bar":               32,
        "stat_boosts_hud":        31,
        "helper_content":         39,
        "hpbar_hud":              28,
        "popout":                  3,
        "tli_listener":            4,
    },
    interfaces.toplevel_osrs_stretch: {   # toplevel_osrs_stretch (Resizable Classic)
        "chat_container":         96,
        "mainmodal":              16,
        "maincrm":                17,
        "overlay_atmosphere":      1,
        "overlay_hud":             8,
        "sidemodal":              74,
        "stone0":                 59,
        "side0":                  76,
        "side1":                  77,
        "side2":                  78,
        "side3":                  79,
        "side4":                  80,
        "side5":                  81,
        "side6":                  82,
        "side7":                  83,
        "side8":                  84,
        "side9":                  85,
        "side10":                 86,
        "side11":                 87,
        "side12":                 88,
        "side13":                 89,
        "sidecrm":                90,
        "pvp_icons":               3,
        "pm_container":           93,
        "orbs":                   33,
        "xp_drops":                9,
        "zeah":                   10,
        "floater":                18,
        "buff_bar":                6,
        "stat_boosts_hud":         5,
        "helper_content":         12,
        "hpbar_hud":               2,
        "popout":                 35,
        "tli_listener":           36,
    },
    interfaces.toplevel_osrs_modern: {   # toplevel_pre_eoc (Resizable Modern)
        "chat_container":         93,
        "mainmodal":              16,
        "maincrm":                17,
        "overlay_atmosphere":      1,
        "overlay_hud":             8,
        "sidemodal":              71,
        "stone0":                 52,
        "side0":                  73,
        "side1":                  74,
        "side2":                  75,
        "side3":                  76,
        "side4":                  77,
        "side5":                  78,
        "side6":                  79,
        "side7":                  80,
        "side8":                  81,
        "side9":                  82,
        "side10":                 83,
        "side11":                 84,
        "side12":                 85,
        "side13":                 86,
        "sidecrm":                87,
        "pvp_icons":               3,
        "pm_container":           90,
        "orbs":                   33,
        "xp_drops":                9,
        "zeah":                   10,
        "floater":                18,
        "buff_bar":                6,
        "stat_boosts_hud":         5,
        "helper_content":         12,
        "hpbar_hud":               2,
        "popout":                 67,
        "tli_listener":           68,
    },
    interfaces.toplevel_display: {   # toplevel_display — fullscreen world map host
        "chat_container":          2,
        "mainmodal":              14,
        "maincrm":                15,
        "overlay_atmosphere":      9,
        "overlay_hud":            11,
        "sidemodal":              16,
        "side0":                  17,
        "side1":                  18,
        "side2":                  19,
        "side3":                  20,
        "side4":                  21,
        "side5":                  22,
        "side6":                  23,
        "side7":                  24,
        "side8":                  25,
        "side9":                  26,
        "side10":                 27,
        "side11":                 28,
        "side12":                 29,
        "side13":                 30,
        "sidecrm":                31,
        "pvp_icons":              32,
        "pm_container":           33,
        "orbs":                   34,
        "xp_drops":               12,
        "zeah":                   13,
        "floater":                41,
        "buff_bar":                7,
        "stat_boosts_hud":         6,
        "helper_content":          5,
        "hpbar_hud":              10,
        "popout":                 42,
        "tli_listener":           35,
    },
}

# interface id -> component.sym name prefix, for refs.verify()
_FRAME_IFACE_NAMES = {
    interfaces.toplevel_fixed: "toplevel",
    interfaces.toplevel_osrs_stretch: "toplevel_osrs_stretch",
    interfaces.toplevel_osrs_modern: "toplevel_pre_eoc",
    interfaces.toplevel_display: "toplevel_display",
}


# ---------------------------------------------------------------------------
# Varps
# ---------------------------------------------------------------------------

class varps:
    """Player varps (osrs-dumps/symbols/varp.sym).

    Clientcode varps: VARP_RESET zeroes storage but does NOT fire the
    client's clientcode handler, so each must be sent explicitly at
    login or that subsystem stays in its uninitialised boot state.
    "Not sent" is not the same as "sent with value 0".

    dump.varp defines exactly 17 of them and all 17 are declared below,
    marked `cc=N`. player_login_process.CLIENTCODE_VARPS sends 16;
    option_run (173) is sent separately by sync_run_varp_login().
    Anything with a clientcode field must appear in both places.
    """
    aide_tele_timer         = 892
    com_mode                = 43
    corruption              = 2974
    date_minutes            = 3078
    magearena_charge        = 272
    map_clock               = 3079
    musicplay               = 18
    option_areasounds       = 872
    option_attackpriority   = 1107
    option_attackpriority_npc = 1306
    option_master_volume    = 3796
    option_music            = 168
    option_nodef            = 172
    option_run              = 173
    option_sounds           = 169
    tracking_deaths         = 4517
    sa_attack               = 301
    sa_energy               = 300
    lastcastspell           = 108
    autocast_spell_obj      = 4720
    spitfire_coord          = 664

    # --- clientcode varps (dump.varp clientcode=N) ---
    # Must be sent explicitly at login; see the class docstring.
    # option_run (173), option_attackpriority (1107) and
    # option_attackpriority_npc (1306) are declared above.
    qp                          = 101     # cc=13  quest points total
    option_mouse                = 170     # cc=5   0=two-button, 1=one
    option_chat                 = 171     # cc=6   0=show effects, 1=hide
    option_pm                   = 287     # cc=8   0=chatbox, 1=split
    follower_npc                = 447     # cc=17  pet npc type id
    option_chatfilter_disabled  = 1074    # cc=11  0=profanity on, 1=off
    playertarget                = 1075    # cc=19  combat target index
    follower_npc_secondary      = 5612    # cc=17  secondary pet type id
    # Engine-internal, purpose not established — named as in varp.sym
    varplayer_86                = 86      # cc=21
    varplayer_104               = 104     # cc=14
    varplayer_105               = 105     # cc=15
    varplayer_364               = 364     # cc=16
    varplayer_804               = 804     # cc=12
    varplayer_3374              = 3374    # cc=20

    alternate_spells = 439
    areasounds_override = 5588
    bank_locked_slots = 4611
    bank_viewcontainer_obj = 4385
    canoeing_menu = 675
    chat_filter_assist = 1055
    depositbox_requestedquantity = 1794
    farming_tools = 615
    farming_tools2 = 2084
    ge_last_offer_item = 4725
    ge_last_offer_price = 4727
    ge_last_offer_quantity = 4726
    ge_last_searched = 2674
    if1 = 261
    if2 = 262
    if3 = 263
    if4 = 264
    lotr_region = 967
    makexcrafting = 2224
    music_current_track = 3883
    my2arm_perm_1 = 1785
    omnishop_filter = 3872
    omnishop_lastshop = 3874
    omnishop_selected_id = 3869
    omnishop_selected_side_id = 3870
    option_areasounds_override = 5589
    osb5 = 1704
    cws_var_3 = 1047
    poh_nexus_teleport = 1799
    poh_nexus_temp = 1806
    port_tasks_completed = 5207
    prayer0 = 83
    prayer1 = 84
    sailing_boat_cargohold_inv = 5204
    sailing_boat_cargohold_side_whitelist = 5205
    sailing_boat_customisation_boat = 5190
    sailing_boat_selection_current_dock = 5005
    sailing_sidepanel_boat_armour = 5148
    sailing_sidepanel_boat_defence = 5147
    sailing_sidepanel_boat_type = 5117
    sailing_sidepanel_boatstat_total_crushdef = 5161
    sailing_sidepanel_boatstat_total_heavyrangeddef = 5163
    sailing_sidepanel_boatstat_total_lightrangeddef = 5165
    sailing_sidepanel_boatstat_total_magicdef = 5162
    sailing_sidepanel_boatstat_total_slashdef = 5160
    sailing_sidepanel_boatstat_total_stabdef = 5159
    sailing_sidepanel_boatstat_total_standardrangeddef = 5164
    settings_tracking = 2855
    slayer_count = 394
    slayer_target = 395
    soulreaper_stacks = 3784
    toa_invocations_preset_1a = 3680
    toa_invocations_preset_1b = 3681
    toa_invocations_preset_1c = 3682
    toa_invocations_preset_2a = 3683
    toa_invocations_preset_2b = 3684
    toa_invocations_preset_2c = 3685
    toa_invocations_preset_3a = 3686
    toa_invocations_preset_3b = 3687
    toa_invocations_preset_3c = 3688
    toa_invocations_preset_4a = 3689
    toa_invocations_preset_4b = 3690
    toa_invocations_preset_4c = 3691
    toa_invocations_preset_5a = 3692
    toa_invocations_preset_5b = 3693
    toa_invocations_preset_5c = 3694
    toa_mycontroller = 3603
    tracking_coins_lost = 4513
    tradingpost_search = 1151

    poh_nexus_teleport1 = 1800
    poh_nexus_teleport1_temp = 1803
    poh_nexus_teleport2 = 1801
    poh_nexus_teleport2_temp = 1804
    poh_nexus_teleport3 = 1802
    poh_nexus_teleport3_temp = 1805
    poh_nexus_teleport4 = 1809
    poh_nexus_teleport4_temp = 1810
    poh_nexus_teleport5 = 2635
    poh_nexus_teleport5_temp = 2637
    poh_nexus_teleport6 = 2636
    poh_nexus_teleport6_temp = 2638
    poh_nexus_teleport7 = 4199
    poh_nexus_teleport7_temp = 4200
    poh_nexus_teleport8 = 5413
    poh_nexus_teleport8_temp = 5415
    poh_nexus_teleport9 = 5414
    poh_nexus_teleport9_temp = 5416
    toa_temp_transmit_1 = 3588
    toa_temp_transmit_2 = 3589
    toa_temp_transmit_3 = 3590
    toa_temp_transmit_4 = 3591
    toa_temp_transmit_5 = 3592


# ---------------------------------------------------------------------------
# Varbits
# ---------------------------------------------------------------------------

class varbits:
    """Player varbits (osrs-dumps/symbols/varbit.sym)."""
    shop_quantity                 = 6348
    # settings
    settings_category             = 9656
    settings_selected_setting     = 9657
    floater_is_searching          = 16073
    floater_search_listen_for_keyboard = 16074
    desktop_shiftclickdrop_enabled  = 11556
    option_acceptaid                = 4180
    option_areasounds_saved         = 12428
    option_master_volume_saved      = 14817
    option_music_saved              = 12426
    option_sounds_saved             = 12427
    resizable_stone_arrangement     = 4607
    settings_hd_new_renderer_toggle = 16617
    settings_side_panel_tab         = 9683
    chatbox_scrollbarside           = 6374
    skull_prevent_enabled           = 13131

    # All Settings dropdowns (get-but-not-set, client-side writes)
    agility_helper_highlight_shortcuts = 13135
    antidrag_disablekey             = 13829
    antidrag_key                    = 13828
    br_custom_fog_colour            = 11865
    hpbar_hud_boss_percentage_enabled = 14708
    music_area_mode                 = 12233
    runinvert_mode                  = 13132
    settings_chat_timestamps        = 12384
    side_container_steel            = 12135
    stat_boosts_hud_num_displays    = 12375

    # tabs / hud
    combat_weapon_category          = 357
    music_current_playlist          = 19731
    quickprayer_active              = 4103
    side_journal_tab                = 8168
    xpdrops_enabled                 = 4702

    # world map
    minimap_toggle                  = 12986   # varp toplevel_temp bit 18
    worldmap_disable_key            = 10294   # mobile_options_transmit bit 8
    worldmap_toggles                = 5640    # varp worldmap_perm bits 0-4

    # combat tab / autocast
    autocast_set                    = 275     # varp 108 bit 0
    autocast_spell                  = 276     # varp 108 bits 1-31
    autocast_defmode                = 2668    # varp 439 bit 8

    # prayer filter menu (541:42), comsub 0..n
    prayer_filter_blocklowtier      = 6574

    varrock_ge_teleport             = 4585
    seers_camelot_teleport          = 4560
    yanille_teleport_location       = 4548
    magic_filter_blockcombat        = 6605
    magic_filter_blocklacklevel     = 6607
    magic_filter_blocklackrunes     = 6608
    magic_filter_blocklocked        = 12137
    magic_filter_blockteleport      = 6609
    magic_filter_blockutility       = 6606
    magic_spellbook_blockresizing   = 6548

    # emotes
    emote_uri_transform             = 5104
    emote_zombie_dance              = 1920
    emote_zombie_hand               = 1000
    emote_zombie_walk               = 1921
    lost_tribe_quest                = 532
    sos_emote_doh                   = 2310
    sos_emote_flap                  = 2309
    sos_emote_idea                  = 2311
    sos_emote_stamp                 = 2312

    antifire_potion = 3981
    arceuus_corruption = 12136
    arceuus_corruption_cooldown = 12288
    arceuus_dark_lure_cooldown = 12289
    arceuus_death_charge_active = 12411
    death_charge_scroll_used = 16269
    arceuus_death_charge_cooldown = 12138
    arceuus_offering_cooldown = 12423
    arceuus_shadow_veil_active = 12414
    arceuus_shadow_veil_cooldown = 12291
    arceuus_vile_vigour_cooldown = 12292
    arceuus_ward_cooldown = 12293
    corruption_target_iterations = 12142
    bank_bankops_toggle_on = 16125
    bank_chugging_fill_open = 17871
    bank_currenttab = 4150
    bank_depositpotion = 11437
    bank_fillermode = 6281
    bank_hidebanktut = 10336
    bank_hidedepositcontainers = 19721
    bank_hidedepositinv = 8352
    bank_hidedepositworn = 5364
    bank_hidesideops = 10079
    bank_insertmode = 3959
    bank_leaveplaceholders = 3755
    bank_popuptab_open = 19722
    bank_quantity_type = 6590
    bank_requestedquantity = 3960
    bank_setting_forget_popup = 19723
    bank_showincinerator = 5102
    bank_side_slot_ignoreinvlocks = 5450
    bank_side_slot_showop = 15915
    bank_tab_1 = 4171
    bank_tab_2 = 4172
    bank_tab_3 = 4173
    bank_tab_4 = 4174
    bank_tab_5 = 4175
    bank_tab_6 = 4176
    bank_tab_7 = 4177
    bank_tab_8 = 4178
    bank_tab_9 = 4179
    bank_viewcontainer = 9727
    bank_withdrawnotes = 3958
    busy = 12393
    cargo_hold_draw_stacked = 19592
    charges_eye_of_ayak_quantity = 16623
    charges_warped_sceptre_quantity = 16155
    chatmodal_unclamp = 10670
    cutscene_status = 542
    depositbox_hidedepositworn = 20095
    depositbox_mode = 4430
    draw_distance_max_override = 18141
    fairyring_1 = 3985
    fairyring_2 = 3986
    fairyring_3 = 3987
    fairyring_fave_1 = 20240
    fairyring_fave_2 = 20241
    fairyring_fave_3 = 20242
    fairyring_fave_4 = 20243
    fairyring_fave_5 = 20244
    fairyring_fave_6 = 20245
    fairyring_fave_7 = 20246
    fairyring_fave_8 = 20247
    fairyring_fave_9 = 20248
    fairyring_fave_10 = 20249
    fairyring_lastloc = 5374
    fairyring_lastloc_set = 20250
    fairyrings_favourite_opvis = 20239
    farming_tools_bottomless_bucket_quantity = 7916
    farming_tools_bottomless_bucket_type = 7915
    farming_tools_fairysecateurs = 1848
    farming_tools_selectedquantity = 7792
    farming_tools_wateringcan = 1439
    fov_clamp = 4606
    ge_newoffer_quantity = 4396
    ge_newoffer_type = 4397
    ge_price_custom = 4284
    ge_selectedslot = 4439
    gim_shared_bank_hasedited = 4602
    gravestone_tli_hide = 12139
    hnt_hint_max_step = 10309
    hnt_hint_step = 10308
    ironman = 1777
    kr_knightwaves_state = 3909
    lost_schematic_eternal_brazier = 19546
    magic_imbue_active = 5438
    minimap_state = 6719
    mm_potion_storage_unlocked = 11295
    option_hide_rooftops_override = 17775
    poh_building_mode = 2176
    poh_teleport_building_mode = 14670
    poh_doors_option = 6269
    poh_house_location = 2187
    poh_house_style = 2188
    poh_nexus_digsite = 6651
    poh_nexus_id = 6670
    poh_nexus_left_click = 6653
    poh_nexus_left_click_temp = 6669
    poh_nexus_tele_scry_mode = 6671
    poh_nexus_xeric = 6617
    poh_tele_toggle = 4744
    port_task_last_cargo_taken = 19590
    port_tasks_completed_today = 19591
    potionstore_previous_tab = 11033
    prayer_allactive = 4101
    prayer_augury_unlocked = 5452
    prayer_preserve_unlocked = 5453
    prayer_rigour_unlocked = 5451
    quickprayer_selected = 4102
    sailing_boarded_boat = 19136
    sailing_boarded_boat_last_dock = 19145
    sailing_boarded_boat_last_standard_dock = 19146
    sailing_boarded_boat_name_1 = 19148
    sailing_boarded_boat_name_2 = 19149
    sailing_boarded_boat_name_3 = 19150
    sailing_boarded_boat_type = 19137
    sailing_boarded_boat_world = 19122
    sailing_boat_1_bottle_previous_port = 19261
    sailing_boat_1_facilities_unaltered = 19262
    sailing_boat_1_hotspot_0 = 19273
    sailing_boat_1_name_2 = 19264
    sailing_boat_1_name_3 = 19265
    sailing_boat_1_owned = 19258
    sailing_boat_1_port = 19260
    sailing_boat_1_sail_pattern = 13313
    sailing_boat_1_stored_hp = 19458
    sailing_boat_1_stored_maxhp = 19463
    boat_repair_cost_warning_dismissed = 19616
    sailing_boat_cargohold_warning_dismissed = 19123
    sailing_boat_customisation_boat_slot = 19525
    sailing_boat_customisation_hotspot_id = 19524
    sailing_boat_customisation_type = 19523
    sailing_boat_facility_lockedin = 19105
    sailing_boat_selection_type = 18553
    sailing_boat_spawned = 19121
    sailing_boat_spawned_angle = 19129
    sailing_boat_spawned_finex = 19141
    sailing_boat_spawned_finez = 19142
    sailing_bt_in_trial = 18410
    sailing_carrying_cargo = 19134
    sailing_charting_generic_board_port_sarim_complete = 18574
    sailing_charting_spyglass_charting_tutor_complete = 18931
    sailing_intro = 18314
    sailing_last_personal_boat_boarded = 18554
    sailing_log_tab_opened = 18572
    sailing_player_is_on_player_boat = 19104
    sailing_port_task_opened_slot = 19135
    sailing_preloaded_anims = 19118
    sailing_previous_boat_data_slot = 19130
    sailing_previous_boat_type_id = 19143
    sailing_shipyard_boat_angle = 19519
    sailing_shipyard_boat_offset_finex = 19520
    sailing_show_charting_hints = 18138
    sailing_sidepanel_ammo_needs_update = 19236
    sailing_sidepanel_boat_acceleration = 19257
    sailing_sidepanel_boat_basespeed = 19250
    sailing_sidepanel_boat_hp = 19181
    sailing_sidepanel_boat_hp_max = 19177
    sailing_sidepanel_boat_move_mode = 19175
    sailing_sidepanel_boat_rapidresistance = 19249
    sailing_sidepanel_boat_icyseas_resistant = 19255
    sailing_sidepanel_boat_speedboost_duration = 19256
    sailing_sidepanel_boat_speedcap = 19251
    sailing_sidepanel_boat_stats_needs_update = 19237
    sailing_sidepanel_facility_helm = 19155
    sailing_sidepanel_facility_hotspot0 = 19156
    sailing_sidepanel_facility_hotspot6 = 19162
    sailing_sidepanel_facility_keel = 19167
    sailing_sidepanel_facility_hull = 19168
    sailing_sidepanel_facility_flag = 19169
    sailing_sidepanel_facility_brazier = 19170
    sailing_sidepanel_facility_trim = 19172
    sailing_sidepanel_facility_sail = 19154
    sailing_sidepanel_helm_status = 19176
    sailing_sidepanel_player_at_helm = 19205
    sailing_sidepanel_player_role = 19233
    sailing_sidepanel_players_on_board_total = 19235
    sailing_sidepanel_repairkits = 19210
    keep_sailing_boat_when_leaving_helm = 18135
    sailing_start_boat_when_setting_heading = 18136
    sailing_sidepanel_sail_button_toggled = 19174
    sailing_sidepanel_shipyard_mode = 19173
    sailing_sidepanel_tabs = 19152
    sailing_sidepanel_visible = 19151
    sailing_sidepanel_visible_from_combat_tab = 19153
    slayer_ammo_unlocked = 3208
    slayer_master = 4067
    slayer_points = 4068
    slayer_tasks_completed = 4069
    slayer_wilderness_tasks_completed = 5617
    smithing_bar_type = 3216
    spellbook = 4070
    stamina_active = 25
    super_antifire_potion = 6101
    toa_client_p0 = 14346
    toa_client_p1 = 14347
    toa_client_p2 = 14348
    toa_client_p3 = 14349
    toa_client_p4 = 14350
    toa_client_p5 = 14351
    toa_client_p6 = 14352
    toa_client_p7 = 14353
    toa_client_partyslot = 14354
    toa_client_partystatus = 14345
    toa_midraidloot_stats_timer = 14344
    toa_midraidloot_energy_active = 14361
    toa_client_primary0 = 14362
    toa_client_primary1 = 14363
    toa_client_primary2 = 14364
    toa_client_primary3 = 14365
    toa_client_primary4 = 14366
    toa_client_primary5 = 14367
    toa_client_primary6 = 14368
    toa_client_primary7 = 14369
    toa_client_raid_level = 14380
    toa_preset_selected = 14541
    tob_lobby_well_contents = 6455
    vengeance_rebound = 2450
    vengeance_timelimit = 2451

    bounty_task_item_counter_1 = 14662
    bounty_task_item_counter_2 = 14663
    bounty_task_item_counter_3 = 14819
    bounty_task_item_counter_4 = 15370
    bounty_task_item_counter_5 = 15397
    poh_nexus_tele_1 = 6654
    poh_nexus_tele_10 = 6663
    poh_nexus_tele_10_temp = 6681
    poh_nexus_tele_11 = 6664
    poh_nexus_tele_11_temp = 6682
    poh_nexus_tele_12 = 6665
    poh_nexus_tele_12_temp = 6683
    poh_nexus_tele_13 = 6666
    poh_nexus_tele_13_temp = 6684
    poh_nexus_tele_14 = 6667
    poh_nexus_tele_14_temp = 6685
    poh_nexus_tele_15 = 6668
    poh_nexus_tele_15_temp = 6686
    poh_nexus_tele_16 = 6554
    poh_nexus_tele_16_temp = 6568
    poh_nexus_tele_17 = 6555
    poh_nexus_tele_17_temp = 6569
    poh_nexus_tele_18 = 6556
    poh_nexus_tele_18_temp = 6582
    poh_nexus_tele_19 = 10080
    poh_nexus_tele_19_temp = 10092
    poh_nexus_tele_1_temp = 6672
    poh_nexus_tele_2 = 6655
    poh_nexus_tele_20 = 10081
    poh_nexus_tele_20_temp = 10093
    poh_nexus_tele_21 = 10082
    poh_nexus_tele_21_temp = 10094
    poh_nexus_tele_22 = 10083
    poh_nexus_tele_22_temp = 10095
    poh_nexus_tele_23 = 10084
    poh_nexus_tele_23_temp = 10096
    poh_nexus_tele_24 = 10085
    poh_nexus_tele_24_temp = 10097
    poh_nexus_tele_25 = 10086
    poh_nexus_tele_25_temp = 10098
    poh_nexus_tele_26 = 10087
    poh_nexus_tele_26_temp = 10099
    poh_nexus_tele_27 = 10088
    poh_nexus_tele_27_temp = 10100
    poh_nexus_tele_28 = 10089
    poh_nexus_tele_28_temp = 10101
    poh_nexus_tele_29 = 10090
    poh_nexus_tele_29_temp = 10102
    poh_nexus_tele_2_temp = 6673
    poh_nexus_tele_3 = 6656
    poh_nexus_tele_30 = 10091
    poh_nexus_tele_30_temp = 10103
    poh_nexus_tele_31 = 10019
    poh_nexus_tele_31_temp = 10024
    poh_nexus_tele_32 = 10020
    poh_nexus_tele_32_temp = 10025
    poh_nexus_tele_33 = 10021
    poh_nexus_tele_33_temp = 10026
    poh_nexus_tele_34 = 10022
    poh_nexus_tele_34_temp = 10027
    poh_nexus_tele_35 = 10023
    poh_nexus_tele_35_temp = 10028
    poh_nexus_tele_36 = 20111
    poh_nexus_tele_36_temp = 20121
    poh_nexus_tele_37 = 20112
    poh_nexus_tele_37_temp = 20122
    poh_nexus_tele_38 = 20113
    poh_nexus_tele_38_temp = 20123
    poh_nexus_tele_39 = 20114
    poh_nexus_tele_39_temp = 20124
    poh_nexus_tele_3_temp = 6674
    poh_nexus_tele_4 = 6657
    poh_nexus_tele_40 = 20115
    poh_nexus_tele_40_temp = 20125
    poh_nexus_tele_41 = 20116
    poh_nexus_tele_41_temp = 20126
    poh_nexus_tele_42 = 20117
    poh_nexus_tele_42_temp = 20127
    poh_nexus_tele_43 = 20118
    poh_nexus_tele_43_temp = 20128
    poh_nexus_tele_44 = 20119
    poh_nexus_tele_44_temp = 20129
    poh_nexus_tele_45 = 20120
    poh_nexus_tele_45_temp = 20130
    poh_nexus_tele_4_temp = 6675
    poh_nexus_tele_5 = 6658
    poh_nexus_tele_5_temp = 6676
    poh_nexus_tele_6 = 6659
    poh_nexus_tele_6_temp = 6677
    poh_nexus_tele_7 = 6660
    poh_nexus_tele_7_temp = 6678
    poh_nexus_tele_8 = 6661
    poh_nexus_tele_8_temp = 6679
    poh_nexus_tele_9 = 6662
    poh_nexus_tele_9_temp = 6680
    port_task_slot_0_cargo_delivered = 19576
    port_task_slot_0_cargo_taken = 19575
    port_task_slot_0_id = 19574
    port_task_slot_1_cargo_delivered = 19579
    port_task_slot_1_cargo_taken = 19578
    port_task_slot_1_id = 19577
    port_task_slot_2_cargo_delivered = 19582
    port_task_slot_2_cargo_taken = 19581
    port_task_slot_2_id = 19580
    port_task_slot_3_cargo_delivered = 19585
    port_task_slot_3_cargo_taken = 19584
    port_task_slot_3_id = 19583
    port_task_slot_4_cargo_delivered = 19588
    port_task_slot_4_cargo_taken = 19587
    port_task_slot_4_id = 19586
    prayer_filter_allowcombinedtier = 6575
    prayer_filter_blockhealing = 6576
    prayer_filter_blocklacklevel = 6577
    prayer_filter_blocklocked = 6578


# Indexed client records. The order here is the order presented to the player.

SKILLMULTI_ITEMS = (
    components.skillmulti_a,
    components.skillmulti_b,
    components.skillmulti_c,
    components.skillmulti_d,
    components.skillmulti_e,
    components.skillmulti_f,
    components.skillmulti_g,
    components.skillmulti_h,
    components.skillmulti_i,
    components.skillmulti_j,
    components.skillmulti_k,
    components.skillmulti_l,
    components.skillmulti_m,
    components.skillmulti_n,
    components.skillmulti_o,
    components.skillmulti_p,
    components.skillmulti_q,
    components.skillmulti_r,
)

SKILLMULTI_ITEM_INDEX = {comp.child: index for index, comp in enumerate(SKILLMULTI_ITEMS)}

FAIRY_RING_FAVOURITE_LABELS = (
    components.fairyrings_log_fave_1,
    components.fairyrings_log_fave_2,
    components.fairyrings_log_fave_3,
    components.fairyrings_log_fave_4,
    components.fairyrings_log_fave_5,
    components.fairyrings_log_fave_6,
    components.fairyrings_log_fave_7,
    components.fairyrings_log_fave_8,
    components.fairyrings_log_fave_9,
    components.fairyrings_log_fave_10,
)

FAIRY_RING_FAVOURITE_CODES = (
    components.fairyrings_log_fave_code_1,
    components.fairyrings_log_fave_code_2,
    components.fairyrings_log_fave_code_3,
    components.fairyrings_log_fave_code_4,
    components.fairyrings_log_fave_code_5,
    components.fairyrings_log_fave_code_6,
    components.fairyrings_log_fave_code_7,
    components.fairyrings_log_fave_code_8,
    components.fairyrings_log_fave_code_9,
    components.fairyrings_log_fave_code_10,
)

FAIRY_RING_FAVOURITE_ICONS = (
    components.fairyrings_log_fave_icon_1,
    components.fairyrings_log_fave_icon_2,
    components.fairyrings_log_fave_icon_3,
    components.fairyrings_log_fave_icon_4,
    components.fairyrings_log_fave_icon_5,
    components.fairyrings_log_fave_icon_6,
    components.fairyrings_log_fave_icon_7,
    components.fairyrings_log_fave_icon_8,
    components.fairyrings_log_fave_icon_9,
    components.fairyrings_log_fave_icon_10,
)

FAIRY_RING_FAVOURITE_VARBITS = (
    varbits.fairyring_fave_1,
    varbits.fairyring_fave_2,
    varbits.fairyring_fave_3,
    varbits.fairyring_fave_4,
    varbits.fairyring_fave_5,
    varbits.fairyring_fave_6,
    varbits.fairyring_fave_7,
    varbits.fairyring_fave_8,
    varbits.fairyring_fave_9,
    varbits.fairyring_fave_10,
)

TOA_INVOCATION_PRESETS = (
    (varps.toa_invocations_preset_1a, varps.toa_invocations_preset_1b, varps.toa_invocations_preset_1c),
    (varps.toa_invocations_preset_2a, varps.toa_invocations_preset_2b, varps.toa_invocations_preset_2c),
    (varps.toa_invocations_preset_3a, varps.toa_invocations_preset_3b, varps.toa_invocations_preset_3c),
    (varps.toa_invocations_preset_4a, varps.toa_invocations_preset_4b, varps.toa_invocations_preset_4c),
    (varps.toa_invocations_preset_5a, varps.toa_invocations_preset_5b, varps.toa_invocations_preset_5c),
)

TOA_PARTY_MEMBER_HP = (
    varbits.toa_client_p0,
    varbits.toa_client_p1,
    varbits.toa_client_p2,
    varbits.toa_client_p3,
    varbits.toa_client_p4,
    varbits.toa_client_p5,
    varbits.toa_client_p6,
    varbits.toa_client_p7,
)

TOA_PARTY_MEMBER_PRIMARY = (
    varbits.toa_client_primary0,
    varbits.toa_client_primary1,
    varbits.toa_client_primary2,
    varbits.toa_client_primary3,
    varbits.toa_client_primary4,
    varbits.toa_client_primary5,
    varbits.toa_client_primary6,
    varbits.toa_client_primary7,
)


# ---------------------------------------------------------------------------
# Client scripts
# ---------------------------------------------------------------------------

class client_scripts:
    """Server-invoked CS2 scripts (osrs-dumps/symbols/clientscript.sym)."""

    autocast_init = 235
    bank_capacity_explanation = 1495
    bank_side_locks_init = 7784
    buff_bar_layout_redraw = 5937
    buff_bar_start = 5931
    camera_set_zoom_limits = 603
    cc_deleteall = 2249
    chatdefault_restoreinput = 2158
    crafting_close = 6125
    crafting_init = 6124
    fade_component = 7059
    fade_overlay = 948
    ge_history_addline = 1645
    ge_history_finish = 1646
    ge_history_init = 1644
    highlight_noclick = 3406
    highlight_noclick_clear = 3407
    highlight_screen = 3409
    highlight_screen_hide_layer = 3412
    highlight_start = 3408
    highlight_textbox = 3413
    highlighting_off = 5485
    highlighting_on = 5487
    if_settextalign = 600
    interface_inv_init = 149
    meslayer_close = 101
    meslayer_mode14 = 750
    music_now_playing_text = 3932
    notification_display_init = 3343
    omnishop_main_info_setup = 7146
    omnishop_main_init = 7140
    omnishop_side_init = 7246
    playermember = 828
    port_task_board_init = 8912
    port_task_info_draw = 8900
    preload_keyframeset = 1846
    pvp_icons_comlevelrange = 5224
    sailing_boat_selection_init = 8621
    sailing_customisation_init = 8809
    sailing_log_hide_popup = 8709
    sailing_sidepanel_store_captain_and_navigator_names = 8776
    sailing_sidepanel_update_and_redraw_captain_and_navigator = 8778
    settings_client_mode = 3998
    settings_set_draw_distance = 6021
    shop_main_init = 1074
    silver_crafting_init = 1596
    skill_guide_v2_init = 1902
    skillmulti_setup = 2046
    stat_boosts_hud_update_restore_down_timer = 4518
    stat_boosts_hud_update_restore_up_timer = 4517
    stat_group_tooltip = 7065
    steelborder = 227
    summary_sidepanel_age_transmit = 3970
    summary_sidepanel_combat_level_transmit = 3954
    toa_hud_statusnames = 6585
    toa_partydetails_addapplicant = 6727
    toa_partydetails_addmember = 6722
    toa_partydetails_finalise = 6729
    toa_partylist_addline = 6601
    toa_speedrun_time_update = 6580
    toplevel_chatbox_resetbackground = 2379
    toplevel_mainmodal_background = 917
    toplevel_mainmodal_open = 2524
    toplevel_sidebutton_switch = 915
    tournament_supplies_listloadouts = 2687
    worldmap_transmitdata = 1749


# ---------------------------------------------------------------------------
# IF_SETEVENTS  (was: COMPONENT_EVENTS, auto-populated at boot)
# ---------------------------------------------------------------------------
# {(iface, child): (start_sub, end_sub, event_mask)}
#
# Previously scattered: install_settings_dropdowns() populated the two
# attack-priority entries, and combat.py / emotes.py / prayer_plugin.py /
# settings_plugin.py / xp_orb.py each mutated the dict at startup. The
# login path iterates this to emit IF_SETEVENTS_V2.
#
# Masks are built lazily in build_component_events() so this module does
# not import api.player_output.interfaces (avoids an import cycle --
# interfaces.py is engine-level and loads before content).

# (iface, child): (start, end, op_numbers)
_EVENT_TABLE = {
    # music jukebox rows -- built by CS2 script9290 with cc_setop(1..5)
    components.music_jukebox: (0, 4095, (1, 2, 3, 4, 5)),
    # settings dropdowns (was auto-detected from struct param_1077/1091)
    components.settings_side_attack_priority_player_buttons: (1, 5, (1,)),
    components.settings_side_attack_priority_npc_buttons: (1, 4, (1,)),
    # settings sliders
    components.settings_side_master_bobble_container: (0, 21, (1,)),
    components.settings_side_music_bobble_container: (0, 21, (1,)),
    components.settings_side_sound_bobble_container: (0, 21, (1,)),
    components.settings_side_areasounds_bobble_container: (0, 21, (1,)),
    components.settings_side_brightness_bobble_container: (0, 21, (1,)),
    components.settings_side_display_dynamic_setting_1_buttons: (1, 3, (1,)),
    components.settings_side_display_dynamic_setting_2_buttons: (1, 3, (1,)),

    # questlist rows — quest entries need OP1..OP5 for click/rightclick
    components.questlist_list: (0, 214, (1, 2, 3, 4, 5)),

    # chatbox achievement click — unlocked achievement notifications
    components.chatbox_chat_achievement_click: (0, 646, (1,)),

    # popout overlay buttons (minimise/close/settings)
    components.popout_buttons: (0, 2, (1,)),

    # ehc_worldhop overlay — world hop listener buttons
    components.ehc_worldhop_buttons: (0, 900, (1,)),

}


def build_component_events(extra=None):
    """Return {(iface, child): (start, end, mask)} for IF_SETEVENTS_V2.

    `extra` merges caller-supplied entries (inventory/worn slots, emote
    grid, prayer filter menu) whose ranges depend on runtime inventory
    sizes and so cannot be written down here.
    """
    from api.player_output.interfaces import IfEvent
    out = {}
    for key, (start, end, ops) in _EVENT_TABLE.items():
        mask = 0
        for op in ops:
            mask |= getattr(IfEvent, f"Op{op}")
        out[key] = (start, end, mask)
    if extra:
        out.update(extra)
    return out


# ---------------------------------------------------------------------------
# Plain varp/varbit toggles  (was: install_auto_handlers)
# ---------------------------------------------------------------------------
# The CS2 tracer classified 77 buttons across the gameframe and produced
# exactly 9 "toggle" handlers. Six of those nine are already claimed by
# content plugins (settings_plugin, prayer_plugin, combat_tab,
# settings_tab), so on_if_button_id_if_absent skipped them. The three
# below are the entire live output of the tracer + generator.
#
# (iface, child): (kind, var_id, var_name)   kind: "varp" | "varbit"
TOGGLES = {
    components.settings_side_display_dynamic_setting_2: (
        "varbit", varbits.settings_hd_new_renderer_toggle,
        "settings_hd_new_renderer_toggle",
    ),
    # mobile orb layouts -- never opened by the desktop gameframe, kept
    # so behaviour matches the old auto system exactly.
    (897, 32): ("varp", varps.sa_attack, "sa_attack"),
    (898, 33): ("varp", varps.sa_attack, "sa_attack"),
}


def register_toggles(bus, on_if_button_id_if_absent):
    """Register TOGGLES on the bus. Returns the number registered."""
    n = 0
    for (iface, child), (kind, vid, vname) in TOGGLES.items():
        n += bool(on_if_button_id_if_absent(
            bus, iface, child, _make_toggle(kind, vid, vname)))
    return n


def _make_toggle(kind, var_id, var_name):
    def handler(session, op, sub=-1, **_):
        pv = session.varps
        get = pv.get_varbit if kind == "varbit" else pv.get_varp
        set_ = pv.set_varbit if kind == "varbit" else pv.set_varp
        new = 0 if get(var_id) else 1
        set_(var_id, new)
        logger.info(f"[{session.username}] {var_name} -> {new}")
    handler.__name__ = f"toggle_{var_name}"
    return handler


# ---------------------------------------------------------------------------
# Settings dropdowns  (was: install_settings_dropdowns)
# ---------------------------------------------------------------------------
# Derived previously from three joined dump sources: the
# settings_get_dropdown CS2 switch, dump.struct param_1077/param_1091,
# and the .if3 onload chain. Written down instead. Labels are kept only
# for logging; the client renders its own from the enum.
#
# component: (varp_id, varp_name, [labels])
DROPDOWNS = {
    components.settings_side_attack_priority_player_buttons: (
        varps.option_attackpriority, "option_attackpriority",
        ["Depends on combat levels", "Always right-click",
         "Left-click where available", "Hidden", "Right-click for clanmates"],
    ),
    components.settings_side_attack_priority_npc_buttons: (
        varps.option_attackpriority_npc, "option_attackpriority_npc",
        ["Depends on combat levels", "Always right-click",
         "Left-click where available", "Hidden"],
    ),
}


def register_dropdowns(bus, on_if_button_id_if_absent):
    """Register DROPDOWNS on the bus. Returns the number registered."""
    n = 0
    for comp, (vid, vname, labels) in DROPDOWNS.items():
        n += bool(on_if_button_id_if_absent(
            bus, comp.iface, comp.child,
            _make_dropdown(vid, vname, labels)))
    return n


def _make_dropdown(varp_id, varp_name, labels):
    def handler(session, op, sub=-1, **_):
        if sub < 1 or sub > len(labels):
            return
        val = sub - 1
        session.varps.set_varp(varp_id, val)
        logger.info(f"[{session.username}] {varp_name} -> {labels[val]}({val})")
    handler.__name__ = f"dropdown_{varp_name}"
    return handler


# ---------------------------------------------------------------------------
# verify()  -- rsmod ComponentReferenceResolver equivalent
# ---------------------------------------------------------------------------

_INTERFACE_ALIASES = {
    "account_summary": "account_summary_sidepanel",
    "all_settings": "settings",
    "autocast_picker": "autocast",
    "side_channels": "chatchannel_current",
    "toplevel_fixed": "toplevel",
    "toplevel_osrs_modern": "toplevel_pre_eoc",
}


def verify(dumps_loader, strict=False):
    """Check every declared id against osrs-dumps. Returns a list of errors.

    rsmod resolves each reference by internal name at startup and raises
    CacheTypeHashMismatch when the cache disagrees with the declared
    identity hash. There is no per-component hash in osrs-dumps, so the
    check here is name -> id equality, which catches the case that
    actually bites: a cache revision bump silently shifting child ids.

    Call once during startup. With strict=True a mismatch raises instead
    of logging, which is what you want on a revision bump -- a wrong
    component id shows up as a dead button, not a crash, and dead buttons
    are miserable to trace.
    """
    errors = []
    if dumps_loader is None:
        return ["refs.verify: no dumps_loader"]

    for cls, kind, ids, aliases in (
        (interfaces, "interface", dumps_loader.interface_names, _INTERFACE_ALIASES),
        (client_scripts, "clientscript", dumps_loader.client_script_names, {}),
    ):
        for attr, declared in vars(cls).items():
            if not isinstance(declared, int):
                continue
            symbol = aliases.get(attr, attr)
            actual = ids.get(symbol)
            if actual is None:
                errors.append(f"{kind} {symbol} not in symbols")
            elif actual != declared:
                errors.append(f"{kind} {symbol} declared {declared} but dumps say {actual}")

    comp_ids = dumps_loader.component_ids
    for comp in vars(components).values():
        if not isinstance(comp, Comp):
            continue
        actual = comp_ids.get(comp.name)
        if actual is None:
            errors.append(f"component {comp.name} not in component.sym")
        elif tuple(actual) != (comp.iface, comp.child):
            errors.append(
                f"component {comp.name} declared {comp.iface}:{comp.child} "
                f"but dumps say {actual[0]}:{actual[1]}")

    for fid, table in FRAME_TARGETS.items():
        prefix = _FRAME_IFACE_NAMES.get(fid)
        if prefix is None:
            errors.append(f"FRAME_TARGETS[{fid}]: no interface name declared")
            continue
        for cname, child in table.items():
            actual = comp_ids.get(f"{prefix}:{cname}")
            if actual is None:
                errors.append(f"component {prefix}:{cname} not in component.sym")
            elif tuple(actual) != (fid, child):
                errors.append(
                    f"FRAME_TARGETS[{fid}][{cname}] declared {child} "
                    f"but dumps say {actual[0]}:{actual[1]}")

    for cls, want in ((varps, "varp"), (varbits, "varbit")):
        for attr, vid in vars(cls).items():
            if attr.startswith("_") or not isinstance(vid, int):
                continue
            vtype, actual = dumps_loader.resolve_var(attr)
            if actual is None:
                errors.append(f"{want} {attr} not in symbols")
            elif vtype != want:
                errors.append(f"{attr} declared {want} but dumps say {vtype}")
            elif actual != vid:
                errors.append(
                    f"{want} {attr} declared {vid} but dumps say {actual}")

    if errors:
        for e in errors:
            logger.error(f"refs.verify: {e}")
        if strict:
            raise RuntimeError(
                f"refs.verify: {len(errors)} mismatch(es) against osrs-dumps "
                f"-- cache revision changed? First: {errors[0]}")
    else:
        n_c = sum(1 for v in vars(components).values() if isinstance(v, Comp))
        n_f = sum(len(t) for t in FRAME_TARGETS.values())
        logger.info("refs.verify: interfaces, %d components, %d frame targets, "
                    "varps, varbits and client scripts match osrs-dumps", n_c, n_f)
    return errors

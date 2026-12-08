"""
api/config/refs.py — the single hardcoded UI/settings reference table.

Replaces runtime name resolution (_Resolver, install_auto_handlers,
install_settings_dropdowns) with explicit declarations. Nothing here is
discovered at boot; every id is written down and checked.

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

    IFACE_ALL_SETTINGS is absent from interface.sym but present in
    component.sym; it is written down here rather than special-cased in
    settings_tab.py.
    """
    toplevel_osrs_stretch   = 161
    toplevel_fixed          = 548
    toplevel_osrs_modern    = 164

    all_settings            = 134
    autocast                = 201
    account                 = 109
    chatbox                 = 162
    combat_interface        = 593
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
    side_channels           = 7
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
    equipment_tooltip                                  = Comp(  84,   52, "equipment:tooltip")
    equipment_attackspeedbase                          = Comp(  84,   53, "equipment:attackspeedbase")
    equipment_attackspeedactual                        = Comp(  84,   54, "equipment:attackspeedactual")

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
    548: {   # toplevel (Fixed)
        "chat_container":         11,
        "mainmodal":              41,
        "maincrm":                42,
        "overlay_atmosphere":     27,
        "overlay_hud":            33,
        "sidemodal":              79,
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
    161: {   # toplevel_osrs_stretch (Resizable Classic)
        "chat_container":         96,
        "mainmodal":              16,
        "maincrm":                17,
        "overlay_atmosphere":      1,
        "overlay_hud":             8,
        "sidemodal":              74,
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
    164: {   # toplevel_pre_eoc (Resizable Modern)
        "chat_container":         93,
        "mainmodal":              16,
        "maincrm":                17,
        "overlay_atmosphere":      1,
        "overlay_hud":             8,
        "sidemodal":              71,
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
    165: {   # toplevel_display — fullscreen world map host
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
    548: "toplevel",
    161: "toplevel_osrs_stretch",
    164: "toplevel_pre_eoc",
    165: "toplevel_display",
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
    com_mode                = 43
    musicplay               = 18
    option_areasounds       = 872
    option_attackpriority   = 1107
    option_attackpriority_npc = 1306
    option_master_volume    = 3796
    option_music            = 168
    option_nodef            = 172
    option_run              = 173
    option_sounds           = 169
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


# ---------------------------------------------------------------------------
# Varbits
# ---------------------------------------------------------------------------

class varbits:
    """Player varbits (osrs-dumps/symbols/varbit.sym)."""
    # settings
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

    # spellbook filters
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


# ---------------------------------------------------------------------------
# IF_SETEVENTS  (was: COMPONENT_EVENTS, auto-populated at boot)
# ---------------------------------------------------------------------------
# {(iface, child): (start_sub, end_sub, event_mask)}
#
# Previously scattered: install_settings_dropdowns() populated the two
# attack-priority entries, and combat.py / emotes.py / prayer_plugin.py /
# settings_tab.py / xp_orb.py each mutated the dict at startup. The
# login path iterates this to emit IF_SETEVENTS_V2.
#
# Masks are built lazily in build_component_events() so this module does
# not import api.player_output.interfaces (avoids an import cycle --
# interfaces.py is engine-level and loads before content).

# (iface, child): (start, end, op_numbers)
_EVENT_TABLE = {
    # music jukebox rows -- built by CS2 script9290 with cc_setop(1..5)
    (239, 11):  (0, 4095, (1, 2, 3, 4, 5)),
    # settings dropdowns (was auto-detected from struct param_1077/1091)
    (116, 38):  (1, 5, (1,)),      # attack_priority_player_buttons
    (116, 39):  (1, 4, (1,)),      # attack_priority_npc_buttons
    # settings sliders
    (116, 94):  (0, 21, (1,)),     # master_bobble_container
    (116, 108): (0, 21, (1,)),     # music_bobble_container
    (116, 122): (0, 21, (1,)),     # sound_bobble_container
    (116, 136): (0, 21, (1,)),     # areasounds_bobble_container
    (116, 23):  (0, 21, (1,)),     # brightness_bobble_container
    (116, 40):  (1, 3, (1,)),      # display_dynamic_setting_1_buttons
    (116, 41):  (1, 3, (1,)),      # display_dynamic_setting_2_buttons

    # questlist rows — quest entries need OP1..OP5 for click/rightclick
    (399, 7):   (0, 214, (1, 2, 3, 4, 5)),  # questlist:list

    # chatbox achievement click — unlocked achievement notifications
    (162, 35):  (0, 646, (1,)),    # chatbox:chat_achievement_click

    # popout overlay buttons (minimise/close/settings)
    (728, 6):   (0, 2, (1,)),     # popout:buttons

    # ehc_worldhop overlay — world hop listener buttons
    (896, 1):   (0, 900, (1,)),   # ehc_worldhop:buttons

    # --- All Settings modal (134) ---
    # Rows are cc_create'd by settings_init (settings.if3:18 onload).
    # Ops are client-side cc_setonop and still require the event grant,
    # same as (116, 38)/(116, 39).
    #
    # Only DYNAMIC containers appear here. The static op-bearing
    # components (4 close, 5 tooltip, 7 declutter, 11 searchbar,
    # 26 dropdown_close) already carry `events=` in settings.if3 and
    # must NOT be added -- see the patch doc, section 4.1.
    #
    # Counts are computed by walking enum_422 -> param_745 -> the
    # per-widget-type child counts. Worst case per container:
    #   134:20  174  (Interfaces)
    #   134:19  ~685 (Interfaces, upper bound)
    #   134:22   54  (Display: 21-step brightness + 33-step view dist)
    #   134:24   10  (one per category)
    #   134:29   42  (14-option enum_3506 x 3 children per option)
    # Ranges are sized well above those; the jukebox already uses 4095.
    (134, 20):  (0, 255,  (1, 2)),  # settings_clickzone   -- every row
                                    #   op2 = "Input" on param_2515
                                    #   dropdowns (Interface scaling)
    (134, 19):  (0, 1023, (1,)),    # settings_content     -- tick rects
                                    #   for sliders with param_1105=false
                                    #   (7 of the 10 sliders, incl. all
                                    #   four Audio volume sliders)
    (134, 22):  (0, 127,  (1,)),    # sliderclickzone      -- tick rects
                                    #   for sliders with param_1105=true
    (134, 24):  (0, 15,   (1,)),    # categories_clickzone -- 10 tabs
    (134, 29):  (0, 63,   (1,)),    # dropdown_buttons     -- open dropdown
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
    (116, 28): ("varbit", varbits.settings_hd_new_renderer_toggle,
                "settings_hd_new_renderer_toggle"),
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

    comp_ids = getattr(dumps_loader, "component_ids", {}) or {}
    for attr, comp in vars(components).items():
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
        logger.info(f"refs.verify: {n_c} components + {n_f} frame targets + "
                    f"{len(TOGGLES)} toggles + {len(DROPDOWNS)} dropdowns OK")
    return errors

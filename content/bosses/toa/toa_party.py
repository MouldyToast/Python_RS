"""
ToA party / grouping system — server side.

Place at: content/bosses/toa/toa_party.py

Simplified server-side party model with the REAL client interfaces:
  772 toa_partylist    — party finder (Grouping Obelisk, loc 46068)
  774 toa_partydetails — members view + Apply/Leave/Disband/Kick
  773 toa_lobby        — lobby HUD overlay ("No Party"/"Party"/"Step Inside Now!")
  481 toa_hud          — in-raid HUD (HP orbs)

No persistence, no applicant queue, no cross-world matchmaking — an
in-memory dict keyed by party id.  All wire formats below were verified
against the rev-239 decompiled CS2 scripts (toa_build_harness_v1 +
osrs-dumps), NOT the handoff's assumptions.  Corrections that matter:

  * RESUME_PAUSEBUTTON children are the PROXY layers, not the visible
    buttons:
      - 772:1  (toa_partylist:contents) sub 0=Refresh 1=Make/My Party
               2=Friends filter                      [enum_4794]
      - 772:16 (toa_partylist:list)     sub = party line index 0-44
               [hidden ccs created by addline's finalize block]
      - 774:1  (toa_partydetails:pausebuttons)
               sub 0=Back 1=Refresh 2=Unblock 3=Completions 4=Action
               5=InvocClear 6=PresetsLoad 7=PresetsSave 8-11=tabs
               12+row = Kick / Quit Party            [enum_4792, count 12]
  * toa_partylist_addline (6601) parses 14 pipe fields (not 15):
      leader|m2|m3|m4|m5|m6|m7|m8|count|completions|invocations|
      raid_level|difficulty|age
    and its finalize block (row pausebuttons, scrollbar, button
    unhiding) only runs when line index 44 is sent — so ALL 45 lines
    are always sent, empty string for unused.
  * toa_partydetails is finalized by CS2 6729 (8 ints:
      role, completions, level_extra, raid_level, tab, i5, i6, i7)
    — NOT forcebutton (6745), which *presses* a button and echoes a
    RESUME_PAUSEBUTTON back to the server.
  * 6729 with tab 0/1 installs a ~10s client autorefresh timer that
    presses Refresh (774:1 sub 1).  Our refresh handler reopens the
    modal, which doubles as a live member-list update.
  * PauseButton IF_SETEVENTS are required on each proxy range or the
    client sends nothing (same mechanism as chatmenu 219:1).
  * HP orb varbit encoding (proc toa_hud_statusrefresh):
      0=slot hidden, 1-29=partial fill, 30=dead(red), 31=full.
"""

import logging

from api.config import refs
from api.config.refs import components, interfaces

logger = logging.getLogger("rsprox.toa_party")

# ── interface / component ids (api/config/refs.py) ─────────────────
IF_PARTYLIST    = interfaces.toa_partylist       # 772
IF_PARTYDETAILS = interfaces.toa_partydetails    # 774
IF_LOBBY_HUD    = interfaces.toa_lobby           # 773
IF_RAID_HUD     = refs.interfaces.toa_hud               # in-raid HUD — not declared in
                                    # refs yet (no component of it is
                                    # referenced, only the interface)

# Floater slot on the canonical toplevel — the lobby HUD (773) and the
# in-raid HUD (481) both live here.
FLOATER = components.toplevel_osrs_stretch_floater

PARTYLIST_CONTENTS = components.toa_partylist_contents   # 772:1 control buttons
PARTYLIST_LIST     = components.toa_partylist_list       # 772:16 party rows
PARTYLIST_LINES    = 45             # enum_4793 output count (subs 0-44)

DETAILS_PAUSEBUTTONS = components.toa_partydetails_pausebuttons   # 774:1
DETAILS_SUB_BACK        = 0         # enum_4792
DETAILS_SUB_REFRESH     = 1
DETAILS_SUB_UNBLOCK     = 2
DETAILS_SUB_COMPLETIONS = 3
DETAILS_SUB_ACTION      = 4         # Apply / Leave / Disband
DETAILS_SUB_CLEAR      = 5          # Clear All (invocations tab)
DETAILS_SUB_TAB_BASE    = 8         # 8=Members 9=Applicants
                                    # 10=Invocations 11=Summary
# 774:1 cc layout (partydetails_init allocation order):
#   12-19 kick (12+row, cs2 6725) · 20-27 move up · 28-35 move down
#   (12+8+row / 12+16+row, cs2 5345) · 36-51 applicant accept/decline
#   (unused) · 52-97 invocations (52+enum_4664 index, cs2 6754)
DETAILS_SUB_PRESET_LOAD = 6
DETAILS_SUB_PRESET_SAVE = 7
DETAILS_KICK_BASE       = 12
DETAILS_SORT_UP_BASE    = 20
DETAILS_SORT_DOWN_BASE  = 28
DETAILS_ACCEPT_BASE     = 36        # applicant accept, 36+row (cs2 6746 op1)
DETAILS_DECLINE_BASE    = 44        # applicant decline, 44+row (op10)
DETAILS_INVOC_BASE      = 52
DETAILS_MAX_SUB         = DETAILS_INVOC_BASE + 46 - 1   # = 97

# ── CS2 ids ────────────────────────────────────────────────────────
CS2_HUD_STATUSNAMES     = refs.client_scripts.toa_hud_statusnames      # 8 strings
CS2_PARTYLIST_ADDLINE   = refs.client_scripts.toa_partylist_addline      # (int line, string data14)
CS2_DETAILS_ADDMEMBER   = refs.client_scripts.toa_partydetails_addmember      # (int viewer_role, string data10)
CS2_DETAILS_ADDAPPLICANT = refs.client_scripts.toa_partydetails_addapplicant     # (string data10) — after 8 member rows
CS2_DETAILS_FINALIZE    = refs.client_scripts.toa_partydetails_finalise      # (role, completions, extra, level, tab, 0,0,0)
CS2_SPEEDRUN_TIMER      = refs.client_scripts.toa_speedrun_time_update      # (elapsed game ticks, frozen 0/1);
                                    # -1 = dash.  Client self-installs
                                    # the running ontimer.

LOBBY_NAMES_COMP = components.toa_lobby_names   # 773:5 — server-written
                                    # text (no CS2 touches it)

# Presets: 5 slots × 3 bitfield varps, per player (persist via the
# normal varp save).  Selected slot = varbit 14541 (3592 bits 27-30).
PRESET_SLOTS        = len(refs.TOA_INVOCATION_PRESETS)
VB_PRESET_SELECTED  = refs.varbits.toa_preset_selected
PRESET_CLICK_COMP   = components.toa_partydetails_presets_button_click
                                    # 774:98 — IF_BUTTONX,
                                    # op1=Select op2=Clear, sub=slot
EV_OP1_OP2 = (1 << 32) | (1 << 33)  # IfEvent.Op1 | IfEvent.Op2

# ── varps / varbits (verified vs dump.varbit) ──────────────────────
VARP_MYCONTROLLER = refs.varps.toa_mycontroller            # -1 = no party, else party id
VB_PARTYSTATUS = refs.varbits.toa_client_partystatus              # 0=No Party 1=Party 2=Step Inside Now!
VB_PARTYSLOT   = refs.varbits.toa_client_partyslot              # 1-based own slot
VB_RAID_LEVEL  = refs.varbits.toa_client_raid_level

EV_PAUSEBUTTON = 1 << 0             # IfEvent.PauseButton (dialogs.py)

MAX_PARTY = 8

# ── invocation table (enum_4664 → structs, list index = enum index) ─
# (bit, group, level, name)  bit = param_1159, group = param_1161,
# level = param_1162.  Extracted from rev-239 dump.struct.
INVOCATIONS = [
    (1,  3,  5,  "Try Again"),        (2,  3, 10, "Persistence"),
    (3,  3, 15,  "Softcore Run"),     (4,  3, 25, "Hardcore Run"),
    (5,  4, 10,  "Walk for It"),      (6,  4, 15, "Jog for It"),
    (7,  4, 20,  "Run for It"),       (8,  4, 25, "Sprint for It"),
    (9,  5, 15,  "Need Some Help?"),  (10, 5, 25, "Need Less Help?"),
    (11, 5, 40,  "No Help Needed"),   (12, 9, 50, "Walk the Path"),
    (13, 6, 15,  "Pathseeker"),       (14, 6, 40, "Pathfinder"),
    (15, 6, 50,  "Pathmaster"),       (16, 7, 20, "Quiet Prayers"),
    (17, 7, 20,  "Deadly Prayers"),   (18, 8, 15, "On a Diet"),
    (19, 8, 30,  "Dehydration"),      (20, 8, 15, "Overly Draining"),
    (21, 11, 5,  "Lively Larvae"),    (22, 11, 15, "More Overlords"),
    (23, 11, 10, "Blowing Mud"),      (24, 11, 15, "Medic!"),
    (25, 11, 10, "Aerial Assault"),   (26, 12, 15, "Not Just a Head"),
    (27, 12, 10, "Arterial Spray"),   (28, 12, 5,  "Blood Thinners"),
    (29, 12, 15, "Upset Stomach"),    (30, 10, 20, "Double Trouble"),
    (31, 10, 10, "Keep Back"),        (32, 10, 15, "Stay Vigilant"),
    (33, 10, 20, "Feeling Special?"), (34, 13, 10, "Mind the Gap!"),
    (35, 13, 10, "Gotta Have Faith"), (36, 13, 5,  "Jungle Japes"),
    (37, 13, 10, "Shaking Things Up"),(38, 13, 10, "Boulderdash"),
    (39, 14, 10, "Ancient Haste"),    (40, 14, 10, "Acceleration"),
    (41, 14, 10, "Penetration"),      (42, 14, 10, "Overclocked"),
    (43, 14, 10, "Overclocked 2"),    (44, 14, 50, "Insanity"),
    (45, 15, 200, "Blazing Tombs I"), (46, 15, 200, "Blazing Tombs II"),
]

# Pick-one tier ladders (wiki-confirmed): attempt limit, time limit,
# helper reduction, path level.  Other groups stack.  Group 15 is
# leagues-only — the client hides it (6749 param_1161=15 skip), the
# server refuses it too.
EXCLUSIVE_GROUPS = {3, 4, 5, 6}
LEAGUES_GROUP = 15

# ── module state ───────────────────────────────────────────────────
_server = None
_parties = {}            # party_id -> ToaParty
_player_party = {}       # username(lower) -> party_id
_next_party_id = 1
_list_lines = {}         # username -> [party_id, ...] (last rendered list)
_viewing = {}            # username -> party_id currently shown in 774
_details_tab = {}        # username -> selected 774 tab (0-3)
_lobby_overlay = set()   # usernames with 773 open in the floater slot


class ToaParty:
    """In-memory party. members[0] is ALWAYS the leader (leader leaving
    disbands, so the invariant holds)."""
    __slots__ = ("id", "leader", "members", "raid_level", "entered",
                 "invocations", "applicants")

    def __init__(self, party_id, leader_username):
        self.id = party_id
        self.leader = leader_username        # lowercase
        self.members = [leader_username]     # ordered, max 8
        self.raid_level = 0                  # sum of active invocation levels
        self.entered = False                 # leader has entered the raid
        self.invocations = [0, 0, 0]         # bitfields: bits 1-30 /
                                             # 31-61 / 62+ (procs 6755/6842)
        self.applicants = []                 # pending join requests


# ======================================================================
# Wiring (called from ToaInstanceScript.configure)
# ======================================================================

def init(bus, server):
    """Stash the server ref, register pausebutton dispatch, and hook
    the preset Select/Clear buttons (plain IF_BUTTONX, not
    pausebuttons — their onop cs2 6843 is only a click sound)."""
    global _server
    _server = server
    from api.player_output.dialogs import register_pausebutton_handler
    register_pausebutton_handler(IF_PARTYLIST, _on_partylist_button)
    register_pausebutton_handler(IF_PARTYDETAILS, _on_partydetails_button)
    bus.subscribe_if_absent(
        "if_button",
        (PRESET_CLICK_COMP[0] << 16) | PRESET_CLICK_COMP[1],
        _on_preset_slot_button)
    bus.subscribe_unbound("session_logout", _on_session_logout)
    logger.info("toa_party initialized (772/774 + preset buttons + "
                "logout cleanup)")


# ======================================================================
# Party model operations
# ======================================================================

def get_party(username):
    pid = _player_party.get(username.lower())
    return _parties.get(pid) if pid is not None else None


def create_party(session):
    global _next_party_id
    uname = session.username.lower()
    party = ToaParty(_next_party_id, uname)
    _parties[party.id] = party
    _player_party[uname] = party.id
    _next_party_id += 1
    logger.info(f"[{session.username}] created ToA party {party.id}")
    sync_party(party)
    return party


def join_party(session, party):
    uname = session.username.lower()
    if uname in party.members:
        return True
    if len(party.members) >= MAX_PARTY:
        _mes(session, "That party is full.")
        return False
    if get_party(uname) is not None:
        _mes(session, "You are already in a party.")
        return False
    party.members.append(uname)
    _player_party[uname] = party.id
    for p in _parties.values():
        if uname in p.applicants:
            p.applicants.remove(uname)
    logger.info(f"[{session.username}] joined ToA party {party.id}")
    sync_party(party)
    _mes_party(party, f"{session.username} has joined the party.")
    return True


def leave_party(session):
    uname = session.username.lower()
    party = get_party(uname)
    if party is None:
        return
    if uname == party.leader:
        disband_party(party)
        return
    party.members.remove(uname)
    _player_party.pop(uname, None)
    _clear_membership(session)
    _mes_party(party, f"{session.username} has left the party.")
    sync_party(party)


def kick_member(leader_session, target_username):
    party = get_party(leader_session.username.lower())
    target = target_username.lower()
    if party is None or leader_session.username.lower() != party.leader:
        return
    if target == party.leader or target not in party.members:
        return
    party.members.remove(target)
    _player_party.pop(target, None)
    target_session = _resolve(target)
    if target_session is not None:
        _clear_membership(target_session)
        _mes(target_session, "You have been kicked from the party.")
    sync_party(party)


def disband_party(party):
    logger.info(f"ToA party {party.id} disbanded")
    for uname in list(party.members):
        _player_party.pop(uname, None)
        sess = _resolve(uname)
        if sess is not None:
            _clear_membership(sess)
            _mes(sess, "The party has been disbanded.")
    _parties.pop(party.id, None)


# ======================================================================
# Interface openers
# ======================================================================

def open_party_list(session):
    """Grouping Obelisk / Back button → interface 772.  The client's
    onload hook (toa_partylist_init, cs2 6594) resets %raids_count and
    hides everything, so a full reopen is always clean."""
    from api.player_output.ui_api import (if_open_main_modal,
                                          run_client_script,
                                          if_set_events)
    uname = session.username.lower()
    party = get_party(uname)

    # "Make Party" vs "My Party" label reads %toa_mycontroller.
    session.varps.set_varp(VARP_MYCONTROLLER,
                           party.id if party else -1)
    _flush_varps(session)

    if_open_main_modal(session, IF_PARTYLIST)

    # ALL 45 lines, every time: addline's finalize block (scrollbar,
    # row pausebuttons, unhiding the three control buttons) only runs
    # on line index 44.
    lines = []
    parties = list(_parties.values())
    for i in range(PARTYLIST_LINES):
        if i < len(parties):
            run_client_script(session, CS2_PARTYLIST_ADDLINE, i,
                              _build_partylist_line(parties[i]))
            lines.append(parties[i].id)
        else:
            run_client_script(session, CS2_PARTYLIST_ADDLINE, i, "")
    _list_lines[uname] = lines
    _viewing.pop(uname, None)

    # Authorize the pausebutton packets (chatmenu-style).
    if_set_events(session, PARTYLIST_CONTENTS, start=0, end=2,
                  mask=EV_PAUSEBUTTON)
    if_set_events(session, PARTYLIST_LIST, start=0,
                  end=PARTYLIST_LINES - 1, mask=EV_PAUSEBUTTON)


def open_party_details(session, party, role=None, tab=None):
    """Interface 774 for `party`.  Reopened for every refresh —
    partydetails_init (onload) is the only thing that resets
    %raids_count and clears the member list, so append-only addmember
    calls would otherwise stack rows.  The client's ~10s autorefresh
    (installed by 6729 on tab 0/1) lands in our Refresh handler and
    reopens too, giving a free live member-list update."""
    from api.player_output.ui_api import (if_open_main_modal,
                                          run_client_script,
                                          if_set_events)
    uname = session.username.lower()
    if role is None:
        if uname == party.leader:
            role = 2
        elif uname in party.members:
            role = 1
        elif uname in party.applicants:
            role = 3                # bottom button reads "Withdraw"
        else:
            role = 0
    _viewing[uname] = party.id

    if_open_main_modal(session, IF_PARTYDETAILS)

    # Leader first (invariant: members[0]) — row 0 titles the frame
    # ("Party of X") and, for role-2 viewers, gets "Quit Party"
    # instead of "Kick".
    #
    # ALWAYS exactly 8 rows: addmember increments %raids_count
    # unconditionally, and 6729 computes applicant count as
    # %raids_count - 8, feeding it to a cs2 array allocation
    # (def_int $intarray(n) in proc 6759) that throws on negatives.
    # Empty-string rows are invisible (%raids_count_2 gates the
    # header count and the kick ops).
    for i in range(MAX_PARTY):
        if i < len(party.members):
            data = _build_member_string(party.members[i])
        else:
            data = ""
        run_client_script(session, CS2_DETAILS_ADDMEMBER, role, data)

    # Applicant rows AFTER exactly 8 member rows: they position at
    # %raids_count - 8 and drive the Applicants tab badge + the
    # accept/decline sub indices.
    for applicant_name in party.applicants:
        run_client_script(session, CS2_DETAILS_ADDAPPLICANT,
                          _build_member_string(applicant_name))

    # Finalize: tabs, Back, bottom buttons (Refresh + role action:
    # 0→Apply 1→Leave 2→Disband).  Args: role, completions,
    # level_extra, raid_level, tab, then the three invocation
    # selection bitfields (invocations 0-30 / 31-61 / 62+, read by
    # proc 6755 testbit) — zeros until the invocations sitting.
    if tab is None:
        tab = _details_tab.get(uname, 0)
    _details_tab[uname] = tab
    run_client_script(session, CS2_DETAILS_FINALIZE,
                      role, 0, _inv_count(party), party.raid_level, tab,
                      party.invocations[0], party.invocations[1],
                      party.invocations[2])

    if_set_events(session, DETAILS_PAUSEBUTTONS, start=0,
                  end=DETAILS_MAX_SUB, mask=EV_PAUSEBUTTON)
    if_set_events(session, PRESET_CLICK_COMP, start=0,
                  end=PRESET_SLOTS - 1, mask=EV_OP1_OP2)


def on_obelisk_click(session):
    """Grouping Obelisk (loc 46068) op1."""
    party = get_party(session.username.lower())
    if party is not None:
        open_party_details(session, party)
    else:
        open_party_list(session)


# ======================================================================
# Pausebutton dispatch (registered with dialogs.py)
# ======================================================================

def _on_partylist_button(session, child, sub):
    uname = session.username.lower()
    if child == PARTYLIST_CONTENTS[1]:
        if sub == 0:                        # Refresh
            open_party_list(session)
        elif sub == 1:                      # Make Party / My Party
            party = get_party(uname)
            if party is None:
                party = create_party(session)
            open_party_details(session, party)
        elif sub == 2:                      # Friends filter — client-
            pass                            # side concept; no-op here
    elif child == PARTYLIST_LIST[1]:        # View Party (row click)
        lines = _list_lines.get(uname, [])
        if 0 <= sub < len(lines):
            party = _parties.get(lines[sub])
            if party is not None:
                open_party_details(session, party)
            else:
                _mes(session, "That party no longer exists.")
                open_party_list(session)


def _on_partydetails_button(session, child, sub):
    from api.player_output.ui_api import close_modals
    if child != DETAILS_PAUSEBUTTONS[1]:
        return
    uname = session.username.lower()
    viewed = _parties.get(_viewing.get(uname))
    my = get_party(uname)

    if sub == DETAILS_SUB_BACK:
        open_party_list(session)
    elif sub == DETAILS_SUB_REFRESH:        # button OR ~10s autorefresh
        if viewed is not None:
            open_party_details(session, viewed)
        else:
            open_party_list(session)
    elif sub == DETAILS_SUB_ACTION:
        if viewed is None:
            open_party_list(session)
        elif my is not None and my.id == viewed.id:
            if uname == my.leader:          # Disband
                disband_party(my)
                close_modals(session)
            else:                           # Leave
                leave_party(session)
                open_party_list(session)
        elif my is not None:
            _mes(session, "You are already in a party.")
        elif uname in viewed.applicants:    # Withdraw
            viewed.applicants.remove(uname)
            _mes(session, "You have withdrawn your application.")
            open_party_details(session, viewed)
        else:                               # Apply → applicant queue
            if len(viewed.members) >= MAX_PARTY:
                _mes(session, "That party is full.")
            elif viewed.entered:
                _mes(session, "That party has already begun their raid.")
            else:
                viewed.applicants.append(uname)
                _mes(session, "You have applied to join the party.")
                leader = _resolve(viewed.leader)
                if leader is not None:
                    _mes(leader, f"{_display_name(uname)} has applied "
                                 f"to join your party.")
                open_party_details(session, viewed)
    elif sub == DETAILS_SUB_PRESET_LOAD:
        if my is not None and uname == my.leader and not my.entered:
            slot = session.varps.get_varbit(VB_PRESET_SELECTED)
            if slot < 1 or slot > PRESET_SLOTS:
                _mes(session, "Select a preset slot first.")
            else:
                preset = refs.TOA_INVOCATION_PRESETS[slot - 1]
                my.invocations = _sanitize_invocations(
                    [session.varps.get_varp(varp) for varp in preset])
                _recompute_raid_level(my)
                sync_party(my)
                open_party_details(session, my)
    elif sub == DETAILS_SUB_PRESET_SAVE:
        if my is not None and uname == my.leader:
            slot = session.varps.get_varbit(VB_PRESET_SELECTED)
            if slot < 1 or slot > PRESET_SLOTS:
                _mes(session, "Select a preset slot first.")
            else:
                preset = refs.TOA_INVOCATION_PRESETS[slot - 1]
                for index, varp in enumerate(preset):
                    session.varps.set_varp(varp, my.invocations[index])
                _flush_varps(session)
                _mes(session, f"Invocations saved to preset {slot}.")
                open_party_details(session, my)
    elif DETAILS_SUB_TAB_BASE <= sub < DETAILS_KICK_BASE:
        # Tab click: client waits for a full re-send with the new
        # tab index in 6729.
        if viewed is not None:
            open_party_details(session, viewed,
                               tab=sub - DETAILS_SUB_TAB_BASE)
    elif sub == DETAILS_SUB_UNBLOCK:
        _mes(session, "Blocking is not supported on this server.")
    elif sub == DETAILS_SUB_COMPLETIONS:
        _mes(session, "Raid completions are not tracked yet.")
    elif sub == DETAILS_SUB_CLEAR:
        # Clear All (invocations tab, leader only)
        if my is not None and uname == my.leader and not my.entered:
            my.invocations = [0, 0, 0]
            _recompute_raid_level(my)
            sync_party(my)
            open_party_details(session, my)
    elif DETAILS_KICK_BASE <= sub < DETAILS_SORT_UP_BASE:
        # Kick (row ≥ 1) / Quit Party (own row 0, leader view).
        if my is None or uname != my.leader:
            return
        row = sub - DETAILS_KICK_BASE
        if row == 0:                        # leader "Quit Party" = disband
            disband_party(my)
            close_modals(session)
        elif row < len(my.members):
            kick_member(session, my.members[row])
            open_party_details(session, my)
    elif DETAILS_SORT_UP_BASE <= sub < DETAILS_ACCEPT_BASE:
        # Move up (20-27) / Move down (28-35).  Slot 0 is pinned:
        # members[0]==leader is the invariant behind the frame title,
        # Quit Party row and the primary varbit flags.
        if my is None or uname != my.leader:
            return
        if sub < DETAILS_SORT_DOWN_BASE:
            row, dst = sub - DETAILS_SORT_UP_BASE, sub - DETAILS_SORT_UP_BASE - 1
        else:
            row, dst = sub - DETAILS_SORT_DOWN_BASE, sub - DETAILS_SORT_DOWN_BASE + 1
        if 1 <= row < len(my.members) and 1 <= dst < len(my.members):
            m = my.members
            m[row], m[dst] = m[dst], m[row]
            sync_party(my)                  # slots + HP orbs follow order
            open_party_details(session, my)
    elif DETAILS_ACCEPT_BASE <= sub < DETAILS_INVOC_BASE:
        # Applicant accept (36-43) / decline (44-51), leader only.
        if my is None or uname != my.leader:
            return
        if sub < DETAILS_DECLINE_BASE:
            row, accept = sub - DETAILS_ACCEPT_BASE, True
        else:
            row, accept = sub - DETAILS_DECLINE_BASE, False
        if row >= len(my.applicants):
            return
        target = my.applicants[row]
        if accept:
            target_session = _resolve(target)
            if target_session is None:
                my.applicants.remove(target)
                _mes(session, f"{_display_name(target)} is no longer "
                              f"online.")
            elif join_party(target_session, my):
                _mes(target_session, "Your application was accepted.")
                open_party_details(target_session, my)
            else:
                my.applicants.remove(target)
        else:
            my.applicants.remove(target)
            declined = _resolve(target)
            if declined is not None:
                _mes(declined, "Your application to join the party "
                               "was declined.")
        open_party_details(session, my)
    elif DETAILS_INVOC_BASE <= sub <= DETAILS_MAX_SUB:
        # Invocation toggle (leader only; locked once entered).
        if my is None or uname != my.leader:
            return
        if my.entered:
            _mes(session, "Invocations cannot be changed once the "
                          "raid has begun.")
            return
        idx = sub - DETAILS_INVOC_BASE
        if idx < len(INVOCATIONS) and _inv_toggle(my, idx):
            sync_party(my)                  # raid level varbit 14380
            open_party_details(session, my)
    else:
        logger.info(f"[{session.username}] partydetails sub={sub} "
                    f"unhandled (tab/completions/etc.)")


# ======================================================================
# Varbit sync + HUDs
# ======================================================================

def sync_party(party):
    """Push party varbits + lobby overlay to all online members."""
    from api.player_output.ui_api import if_open_overlay, run_client_script
    status = 2 if party.entered else 1
    names = [_display_name(u) for u in party.members]
    names += [""] * (MAX_PARTY - len(names))

    for idx, uname in enumerate(party.members):
        sess = _resolve(uname)
        if sess is None:
            continue
        v = sess.varps
        v.set_varp(VARP_MYCONTROLLER, party.id)
        v.set_varbit(VB_PARTYSTATUS, status)
        v.set_varbit(VB_PARTYSLOT, idx + 1)
        for i in range(MAX_PARTY):
            if i < len(party.members):
                v.set_varbit(refs.TOA_PARTY_MEMBER_HP[i], _hp_state(_resolve(party.members[i])))
                v.set_varbit(refs.TOA_PARTY_MEMBER_PRIMARY[i],
                             1 if party.members[i] == party.leader else 0)
            else:
                v.set_varbit(refs.TOA_PARTY_MEMBER_HP[i], 0)
                v.set_varbit(refs.TOA_PARTY_MEMBER_PRIMARY[i], 0)
        v.set_varbit(VB_RAID_LEVEL, party.raid_level)
        _flush_varps(sess)
        run_client_script(sess, CS2_HUD_STATUSNAMES, *names)
        # Lobby HUD (773) removed: on live it's zone-gated to the
        # lobby area, which we don't track — opened globally it sits
        # over the main UI.  Members/applicants tabs + the in-raid
        # HUD cover everything it showed.  Close it for anyone who
        # still has it open from before this change; the
        # _lobby_overlay guard keeps this from ever touching the
        # in-raid HUD (481), which shares the floater slot.
        if uname in _lobby_overlay:
            from api.player_output.ui_api import _close_sub
            _close_sub(sess, *FLOATER, "toa_lobby")
            _lobby_overlay.discard(uname)


def set_party_entered(party):
    """Leader entered the raid → 'Step Inside Now!' for stragglers."""
    party.entered = True
    sync_party(party)


def open_raid_hud(session, party=None, elapsed_ticks=0):
    """Overlay 481 in the floater slot (replaces the lobby HUD).
    Varbits must be set first — for party entry sync_party has done it;
    for solo entry we set a one-man party's worth here."""
    from api.player_output.ui_api import if_open_overlay, run_client_script
    uname = session.username.lower()
    if party is None:
        v = session.varps
        v.set_varp(VARP_MYCONTROLLER, -1)
        v.set_varbit(VB_PARTYSTATUS, 0)
        v.set_varbit(VB_PARTYSLOT, 1)
        v.set_varbit(refs.TOA_PARTY_MEMBER_HP[0], _hp_state(session))
        v.set_varbit(refs.TOA_PARTY_MEMBER_PRIMARY[0], 1)
        for i in range(1, MAX_PARTY):
            v.set_varbit(refs.TOA_PARTY_MEMBER_HP[i], 0)
            v.set_varbit(refs.TOA_PARTY_MEMBER_PRIMARY[i], 0)
        _flush_varps(session)
        names = [_display_name(uname)] + [""] * (MAX_PARTY - 1)
        run_client_script(session, CS2_HUD_STATUSNAMES, *names)
    if_open_overlay(session, IF_RAID_HUD)
    # Start the raid timer (cs2 6580): elapsed game ticks, running.
    # Must come after the open — 6580 writes toa_hud:raid_timer with
    # no if_hassub guard.
    run_client_script(session, CS2_SPEEDRUN_TIMER,
                      max(0, int(elapsed_ticks)), 0)
    _lobby_overlay.discard(uname)       # 481 replaced 773 in the slot


def _clear_membership(session):
    """Zero all party varbits + close the lobby overlay."""
    from api.player_output.ui_api import _close_sub
    v = session.varps
    v.set_varp(VARP_MYCONTROLLER, -1)
    v.set_varbit(VB_PARTYSTATUS, 0)
    v.set_varbit(VB_PARTYSLOT, 0)
    for i in range(MAX_PARTY):
        v.set_varbit(refs.TOA_PARTY_MEMBER_HP[i], 0)
        v.set_varbit(refs.TOA_PARTY_MEMBER_PRIMARY[i], 0)
    v.set_varbit(VB_RAID_LEVEL, 0)
    _flush_varps(session)
    uname = session.username.lower()
    if uname in _lobby_overlay:
        _close_sub(session, *FLOATER, "toa_lobby")
        _lobby_overlay.discard(uname)
    _viewing.pop(uname, None)


# ======================================================================
# String builders (wire formats from the decompiled CS2)
# ======================================================================

def _build_partylist_line(party):
    """14 pipe fields for cs2 6601 / ~script632:
    leader|m2..m8|count|completions|invocations|raid_level|difficulty|age
    difficulty renders as raw text; age feeds
    ~raids_partylist_age_init (pass 0)."""
    names = [_display_name(u) for u in party.members[:MAX_PARTY]]
    names += [""] * (MAX_PARTY - len(names))
    level = party.raid_level
    difficulty = ("Expert" if level >= 300
                  else "Normal" if level >= 150 else "Entry")
    return "|".join(names + [str(len(party.members)), "0",
                             str(_inv_count(party)),
                             str(level), difficulty, "0"])


def _build_member_string(username):
    """10 pipe fields for cs2 6722 / ~script6724:
    name|combat|atk|str|rng|mag|def|hp|pray|completions"""
    sess = _resolve(username)
    if sess is None:
        return "|".join([_display_name(username)] + ["0"] * 9)
    from api.stats.stats import (STAT_ATTACK, STAT_STRENGTH, STAT_RANGED,
                                 STAT_MAGIC, STAT_DEFENCE, STAT_HITPOINTS,
                                 STAT_PRAYER)
    from api.combat.combat_formulas.combat_formulas import combat_level
    stats = sess.stats

    def lvl(sid):
        try:
            return stats[sid][0]
        except Exception:
            return 1

    return "|".join([
        _display_name(username), str(combat_level(stats)),
        str(lvl(STAT_ATTACK)), str(lvl(STAT_STRENGTH)),
        str(lvl(STAT_RANGED)), str(lvl(STAT_MAGIC)),
        str(lvl(STAT_DEFENCE)), str(lvl(STAT_HITPOINTS)),
        str(lvl(STAT_PRAYER)), "0",
    ])


# ======================================================================
# Small helpers
# ======================================================================

# ======================================================================
# Invocation state (bit layout from procs 6755 / toa_raid_level 6842)
# ======================================================================

def _inv_field_pos(bit):
    """param_1159 → (bitfield index, bit position)."""
    if bit > 61:
        return 2, bit - 62
    if bit > 30:
        return 1, bit - 31
    return 0, bit


def _inv_is_set(party, idx):
    bit = INVOCATIONS[idx][0]
    field, pos = _inv_field_pos(bit)
    return (party.invocations[field] >> pos) & 1


def _inv_count(party):
    return sum(1 for i in range(len(INVOCATIONS)) if _inv_is_set(party, i))


def _recompute_raid_level(party):
    party.raid_level = sum(
        INVOCATIONS[i][2] for i in range(len(INVOCATIONS))
        if _inv_is_set(party, i))


def _inv_toggle(party, idx):
    """Toggle invocation `idx`.  Activating a member of an exclusive
    tier ladder (groups 3/4/5/6) deactivates its siblings first.
    Returns False for refused toggles (leagues-only)."""
    bit, group, _level, _name = INVOCATIONS[idx]
    if group == LEAGUES_GROUP:
        return False
    field, pos = _inv_field_pos(bit)
    if _inv_is_set(party, idx):
        party.invocations[field] &= ~(1 << pos)
    else:
        if group in EXCLUSIVE_GROUPS:
            for j, (b2, g2, _l2, _n2) in enumerate(INVOCATIONS):
                if g2 == group and j != idx and _inv_is_set(party, j):
                    f2, p2 = _inv_field_pos(b2)
                    party.invocations[f2] &= ~(1 << p2)
        party.invocations[field] |= 1 << pos
    _recompute_raid_level(party)
    return True


def _sanitize_invocations(fields):
    """Mask loaded preset bitfields to bits that exist in the table,
    excluding leagues-only invocations."""
    masks = [0, 0, 0]
    for bit, group, _level, _name in INVOCATIONS:
        if group == LEAGUES_GROUP:
            continue
        field, pos = _inv_field_pos(bit)
        masks[field] |= 1 << pos
    return [fields[i] & masks[i] for i in range(3)]


def _on_preset_slot_button(session=None, op=1, sub=-1, **_):
    """IF_BUTTONX on 774:98 — op1 = Select slot, op2 = Clear slot.
    Varp changes auto-flush after the if_button bus dispatch."""
    if session is None or not (0 <= sub < PRESET_SLOTS):
        return
    uname = session.username.lower()
    my = get_party(uname)
    if my is None or uname != my.leader:
        return
    if op == 1:                             # Select (highlight slot)
        session.varps.set_varbit(VB_PRESET_SELECTED, sub + 1)
    elif op == 2:                           # Clear slot
        preset = refs.TOA_INVOCATION_PRESETS[sub]
        for varp in preset:
            session.varps.set_varp(varp, 0)
    else:
        return
    _flush_varps(session)
    open_party_details(session, my)         # redraw 6839 with new state


# ======================================================================
# Small helpers
# ======================================================================

def _hp_state(sess):
    """HP orb varbit: 0=hidden 1-29=partial 30=dead 31=full
    (proc toa_hud_statusrefresh: fill height = min(26, v-1))."""
    if sess is None:
        return 31
    max_hp = max(1, getattr(sess, "max_hp", 1) or 1)
    hp = getattr(sess, "hp", max_hp)
    if hp <= 0:
        return 30
    if hp >= max_hp:
        return 31
    return max(1, min(29, 1 + round(hp / max_hp * 28)))


def _resolve(username):
    """username (any case) → live PlayerSession or None."""
    if _server is None:
        return None
    target = username.lower()
    for sess in _server._players.values():
        if sess.username.lower() == target and sess.logged_in:
            return sess
    return None


def _display_name(username):
    return username.capitalize()


# _flush_varps: canonical body lives in api/player_output/output.py
# (batch 1, move #3b).
from api.player_output.output import _flush_varps


def _mes(session, text):
    from api.player_output.ui_api import mes
    mes(session, text)


def _mes_party(party, text):
    for uname in party.members:
        sess = _resolve(uname)
        if sess is not None:
            _mes(sess, text)


# ======================================================================
# Logout / disconnect cleanup
# ======================================================================

def _on_session_logout(session=None, **_):
    """Bus: session_logout — remove the player from their party (or
    disband if leader) and scrub per-session tracking dicts.  Fires
    BEFORE the slot is popped from the players dict, so _resolve and
    packet sends still work for remaining members."""
    if session is None:
        return
    uname = session.username.lower()
    party = get_party(uname)
    if party is not None:
        # leave_party handles leader-vs-member branching (leader →
        # disband, member → remove + sync remaining).  Packet sends
        # to the logging-out player are harmless — the writer is
        # still open at this point in the logout sequence.
        leave_party(session)
    # Withdraw from any pending applicant lists
    for p in list(_parties.values()):
        if uname in p.applicants:
            p.applicants.remove(uname)
    # Scrub per-session tracking
    _lobby_overlay.discard(uname)
    _viewing.pop(uname, None)
    _list_lines.pop(uname, None)
    _details_tab.pop(uname, None)


# ======================================================================
# Raid HUD teardown (called from toa_instance on player leave)
# ======================================================================

def close_raid_hud(session):
    """Close the in-raid HUD overlay (481) in the floater slot.
    Called when the player leaves the instance — the varbits are
    stale at that point and the overlay must not persist into the
    overworld."""
    from api.player_output.ui_api import _close_sub
    _close_sub(session, *FLOATER, "toa_raid_hud")
    _lobby_overlay.discard(session.username.lower())


def reset_party_entered(owner_username):
    """Instance destroyed → the party can re-enter.  Resets the
    'entered' flag and syncs varbits so members see 'Party' instead
    of 'Step Inside Now!'."""
    party = get_party(owner_username)
    if party is None:
        return
    if not party.entered:
        return
    party.entered = False
    sync_party(party)


# ======================================================================
# In-raid HP orb sync (called every N ticks by the instance controller)
# ======================================================================

def sync_hp_orbs(inst_session, manager):
    """Recompute HP orb varbits (14346-14353) from each party
    member's live hp/max_hp and push to all online members.

    The varbits layer dirty-tracks internally: set_varbit with the
    same value is a no-op, and flush_changed only sends varps that
    actually moved.  Safe to call every tick."""
    owner = inst_session.owner
    party = get_party(owner)

    if party is None:
        # Solo player — one orb in slot 0
        player = _resolve(owner)
        if player is None:
            return
        player.varps.set_varbit(refs.TOA_PARTY_MEMBER_HP[0], _hp_state(player))
        _flush_varps(player)
        return

    # Party: compute all 8 slot HP states once
    hp_states = []
    for i in range(MAX_PARTY):
        if i < len(party.members):
            hp_states.append(_hp_state(_resolve(party.members[i])))
        else:
            hp_states.append(0)

    # Push to every online member (dirty-tracking avoids redundant
    # packets when HP hasn't changed)
    for member_name in party.members:
        sess = _resolve(member_name)
        if sess is None:
            continue
        for i in range(MAX_PARTY):
            sess.varps.set_varbit(refs.TOA_PARTY_MEMBER_HP[i], hp_states[i])
        _flush_varps(sess)

import logging
from dataclasses import dataclass
from itertools import islice

from api.config import refs
from api.config.refs import components, interfaces
from api.player_output.dialogs import register_modal_pausebutton
from api.player_output.interfaces import IfEvent
from api.player_output.output import _flush_varps
from api.player_output.ui_api import (
    MAINMODAL, if_close_overlay, if_close_sub, if_open_main_modal, if_open_overlay,
    if_set_events, mes, run_client_script,
)
from api.script.script_dsl import modal_open, on_modal_button
from content.bosses.toa.toa_mechanics import is_raid_member
from engine.game.player_queue import is_delayed

logger = logging.getLogger("rsprox.toa_party")

IF_PARTYLIST    = interfaces.toa_partylist       # 772
IF_PARTYDETAILS = interfaces.toa_partydetails    # 774
IF_RAID_HUD = interfaces.toa_hud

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
DETAILS_SUB_PRESET_LOAD = 6
DETAILS_SUB_PRESET_SAVE = 7
DETAILS_KICK_BASE       = 12
DETAILS_SORT_UP_BASE    = 20
DETAILS_SORT_DOWN_BASE  = 28
DETAILS_ACCEPT_BASE     = 36        # applicant accept, 36+row (cs2 6746 op1)
DETAILS_DECLINE_BASE    = 44        # applicant decline, 44+row (op10)
DETAILS_INVOC_BASE      = 52

CS2_HUD_STATUSNAMES     = refs.client_scripts.toa_hud_statusnames      # 8 strings
CS2_PARTYLIST_ADDLINE   = refs.client_scripts.toa_partylist_addline      # (int line, string data14)
CS2_DETAILS_ADDMEMBER   = refs.client_scripts.toa_partydetails_addmember      # (int viewer_role, string data10)
CS2_DETAILS_ADDAPPLICANT = refs.client_scripts.toa_partydetails_addapplicant     # (string data10) — after 8 member rows
CS2_DETAILS_FINALIZE    = refs.client_scripts.toa_partydetails_finalise      # (role, completions, extra, level, tab, 0,0,0)
CS2_SPEEDRUN_TIMER      = refs.client_scripts.toa_speedrun_time_update      # (elapsed game ticks, frozen 0/1);
                                    # -1 = dash.  Client self-installs
                                    # the running ontimer.

# Presets: 5 slots × 3 bitfield varps, per player (persist via the
# normal varp save).  Selected slot = varbit 14541 (3592 bits 27-30).
PRESET_SLOTS        = len(refs.TOA_INVOCATION_PRESETS)
VB_PRESET_SELECTED  = refs.varbits.toa_preset_selected
PRESET_CLICK_COMP   = components.toa_partydetails_presets_button_click

VARP_MYCONTROLLER = refs.varps.toa_mycontroller            # -1 = no party, else party id
VB_PARTYSTATUS = refs.varbits.toa_client_partystatus              # 0=No Party 1=Party 2=Step Inside Now!
VB_PARTYSLOT   = refs.varbits.toa_client_partyslot              # 1-based own slot
VB_RAID_LEVEL  = refs.varbits.toa_client_raid_level


MAX_PARTY = 8
ROLE_VISITOR = 0
ROLE_MEMBER = 1
ROLE_LEADER = 2
ROLE_APPLICANT = 3

# (bit, group, level, name)  bit = param_1159, group = param_1161,
# level = param_1162.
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

DETAILS_MAX_SUB = DETAILS_INVOC_BASE + len(INVOCATIONS) - 1
EXCLUSIVE_GROUPS = {3, 4, 5, 6}
LEAGUES_GROUP = 15


class ToaParty:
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


@dataclass(frozen=True)
class PartyDetails:
    party: ToaParty
    role: int
    tab: int
    members: tuple[str, ...]
    applicants: tuple[str, ...]


def _role(party, name):
    if name == party.leader:
        return ROLE_LEADER
    if name in party.members:
        return ROLE_MEMBER
    if name in party.applicants:
        return ROLE_APPLICANT
    return ROLE_VISITOR


def _same_row(shown, current, row):
    return 0 <= row < len(shown) and row < len(current) and shown[row] == current[row]


def _clear_membership(session):
    session.varps.set_varp(VARP_MYCONTROLLER, -1)
    session.varps.set_varbit(VB_PARTYSTATUS, 0)
    _flush_varps(session)


def _hp_state(player, state):
    if player is None:
        return 31
    if state.is_ghost:
        return 30
    if player.hp <= 0:
        return 1
    return 1 + min(26, max(1, player.hp * 26 // max(1, player.max_hp)))


def sync_raid_hud(instance, manager, *, roster_changed=False):
    raid = instance.toa_raid
    roster = raid.original_players
    viewers = {p.username.lower(): p for p in manager._players_in(instance)
               if p.logged_in and is_raid_member(instance, p)}
    states = [_hp_state(viewers.get(name), raid.player_states[name]) for name in roster]
    states.extend([0] * (MAX_PARTY - len(roster)))
    if roster_changed:
        names = [_display_name(name) for name in roster] + [""] * (MAX_PARTY - len(roster))
    for name, player in viewers.items():
        v = player.varps
        if not roster_changed and all(v.get_varbit(bit) == value
                                      for bit, value in zip(refs.TOA_PARTY_MEMBER_HP, states)):
            continue
        if roster_changed:
            v.set_varbit(VB_PARTYSLOT, roster.index(name) + 1)
            v.set_varbit(VB_RAID_LEVEL, raid.raid_level)
            for index, bit in enumerate(refs.TOA_PARTY_MEMBER_PRIMARY):
                v.set_varbit(bit, int(index == 0))
        for bit, value in zip(refs.TOA_PARTY_MEMBER_HP, states):
            v.set_varbit(bit, value)
        _flush_varps(player)
        if roster_changed:
            run_client_script(player, CS2_HUD_STATUSNAMES, *names)


def open_raid_hud(player, elapsed_ticks):
    if_open_overlay(player, IF_RAID_HUD)
    run_client_script(player, CS2_SPEEDRUN_TIMER, max(0, elapsed_ticks), 0)


def close_raid_hud(player):
    if_close_overlay(player, IF_RAID_HUD)
    for bit in (VB_PARTYSLOT, VB_RAID_LEVEL, *refs.TOA_PARTY_MEMBER_HP, *refs.TOA_PARTY_MEMBER_PRIMARY):
        player.varps.set_varbit(bit, 0)
    _flush_varps(player)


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


def _display_name(username):
    return username.capitalize()


class PartyHandlers:
    """Keep party views, membership and player lookup on the registering server."""

    def __init__(self, bus, server):
        self.server = server
        self._parties = {}
        self._player_party = {}
        self._next_party_id = 1
        register_modal_pausebutton(bus, IF_PARTYLIST, self._on_partylist_button)
        register_modal_pausebutton(bus, IF_PARTYDETAILS, self._on_partydetails_button)
        on_modal_button(bus, PRESET_CLICK_COMP, (IF_PARTYDETAILS,), self._on_preset_slot_button,
                        ops=(1, 2), dynamic=True)
        bus.subscribe_unbound("session_logout", self._on_session_logout)
        logger.info("toa_party initialized (772/774 + preset buttons + "
                    "logout cleanup)")

    def _leader_view(self, session, view):
        return (isinstance(view, PartyDetails) and view.role == ROLE_LEADER
                and self.get_party(session.username) is view.party
                and session.username.lower() == view.party.leader)

    def get_party(self, username):
        pid = self._player_party.get(username.lower())
        return self._parties.get(pid) if pid is not None else None

    def create_party(self, session):
        uname = session.username.lower()
        party = ToaParty(self._next_party_id, uname)
        self._parties[party.id] = party
        self._player_party[uname] = party.id
        self._next_party_id += 1
        logger.info(f"[{session.username}] created ToA party {party.id}")
        self.sync_party(party)
        return party

    def join_party(self, session, party):
        uname = session.username.lower()
        if uname in party.members:
            return True
        if len(party.members) >= MAX_PARTY:
            mes(session, "That party is full.")
            return False
        if self.get_party(uname) is not None:
            mes(session, "You are already in a party.")
            return False
        party.members.append(uname)
        self._player_party[uname] = party.id
        for p in self._parties.values():
            if uname in p.applicants:
                p.applicants.remove(uname)
        logger.info(f"[{session.username}] joined ToA party {party.id}")
        self.sync_party(party)
        self._mes_party(party, f"{session.username} has joined the party.")
        return True

    def leave_party(self, session):
        uname = session.username.lower()
        party = self.get_party(uname)
        if party is None:
            return
        if uname == party.leader:
            self.disband_party(party)
            return
        party.members.remove(uname)
        self._player_party.pop(uname, None)
        _clear_membership(session)
        self._mes_party(party, f"{session.username} has left the party.")
        self.sync_party(party)

    def kick_member(self, leader_session, target_username):
        party = self.get_party(leader_session.username.lower())
        target = target_username.lower()
        if party is None or leader_session.username.lower() != party.leader:
            return
        if target == party.leader or target not in party.members:
            return
        party.members.remove(target)
        self._player_party.pop(target, None)
        target_session = self.resolve_player(target)
        if target_session is not None:
            _clear_membership(target_session)
            mes(target_session, "You have been kicked from the party.")
            self._refresh_details(target_session, party)
        self.sync_party(party)

    def disband_party(self, party):
        logger.info(f"ToA party {party.id} disbanded")
        for uname in list(party.members):
            self._player_party.pop(uname, None)
            sess = self.resolve_player(uname)
            if sess is not None:
                _clear_membership(sess)
                mes(sess, "The party has been disbanded.")
        self._parties.pop(party.id, None)

    def open_party_list(self, session):
        party = self.get_party(session.username)
        session.varps.set_varp(VARP_MYCONTROLLER, party.id if party else -1)
        _flush_varps(session)

        listed = tuple(islice(self._parties.values(), PARTYLIST_LINES))
        if_open_main_modal(session, IF_PARTYLIST, data=listed)
        for row in range(PARTYLIST_LINES):
            line = _build_partylist_line(listed[row]) if row < len(listed) else ""
            run_client_script(session, CS2_PARTYLIST_ADDLINE, row, line)
        if_set_events(session, PARTYLIST_CONTENTS, 0, 2, IfEvent.PauseButton)
        if_set_events(session, PARTYLIST_LIST, 0, PARTYLIST_LINES - 1, IfEvent.PauseButton)

    def open_party_details(self, session, party, *, tab=None):
        if tab is None:
            previous = getattr(session, "main_modal_data", None)
            tab = previous.tab if isinstance(previous, PartyDetails) and previous.party is party else 0
        role = _role(party, session.username.lower())
        view = PartyDetails(party, role, tab, tuple(party.members), tuple(party.applicants))
        if_open_main_modal(session, IF_PARTYDETAILS, data=view)
        for row in range(MAX_PARTY):
            member = self._build_member_string(view.members[row]) if row < len(view.members) else ""
            run_client_script(session, CS2_DETAILS_ADDMEMBER, role, member)
        for name in view.applicants:
            run_client_script(session, CS2_DETAILS_ADDAPPLICANT, self._build_member_string(name))
        run_client_script(session, CS2_DETAILS_FINALIZE, role, 0, _inv_count(party),
                          party.raid_level, tab, *party.invocations)
        if_set_events(session, DETAILS_PAUSEBUTTONS, 0, DETAILS_MAX_SUB, IfEvent.PauseButton)
        if_set_events(session, PRESET_CLICK_COMP, 0, PRESET_SLOTS - 1, IfEvent.Op1 | IfEvent.Op2)

    def _refresh_details(self, session, party):
        if not modal_open(session, (IF_PARTYDETAILS,)) or is_delayed(session):
            return
        if not session.ui.has_event(*DETAILS_PAUSEBUTTONS, DETAILS_SUB_REFRESH, IfEvent.PauseButton):
            return
        view = session.main_modal_data
        if isinstance(view, PartyDetails) and view.party is party:
            self.open_party_details(session, party)

    def on_obelisk_click(self, session):
        party = self.get_party(session.username)
        if party is None:
            self.open_party_list(session)
        else:
            self.open_party_details(session, party)

    def _on_partylist_button(self, session, child, sub):
        listed = session.main_modal_data
        if not isinstance(listed, tuple):
            return
        if child == PARTYLIST_CONTENTS[1]:
            if sub == 0:
                self.open_party_list(session)
            elif sub == 1:
                party = self.get_party(session.username) or self.create_party(session)
                self.open_party_details(session, party)
        elif child == PARTYLIST_LIST[1] and 0 <= sub < len(listed):
            party = listed[sub]
            if self._parties.get(party.id) is party:
                self.open_party_details(session, party)
            else:
                mes(session, "That party no longer exists.")
                self.open_party_list(session)

    def _on_partydetails_button(self, session, child, sub):
        view = session.main_modal_data
        if child != DETAILS_PAUSEBUTTONS[1] or not isinstance(view, PartyDetails):
            return
        party = view.party
        if sub == DETAILS_SUB_BACK or self._parties.get(party.id) is not party:
            self.open_party_list(session)
        elif sub == DETAILS_SUB_REFRESH:
            self.open_party_details(session, party)
        elif DETAILS_SUB_TAB_BASE <= sub < DETAILS_KICK_BASE:
            self.open_party_details(session, party, tab=sub - DETAILS_SUB_TAB_BASE)
        elif sub == DETAILS_SUB_ACTION:
            self._party_action(session, view)
        elif sub == DETAILS_SUB_UNBLOCK:
            mes(session, "Blocking is not supported on this server.")
        elif sub == DETAILS_SUB_COMPLETIONS:
            mes(session, "Raid completions are not tracked yet.")
        elif self._leader_view(session, view):
            self._leader_action(session, view, sub)

    def _party_action(self, session, view):
        party = view.party
        name = session.username.lower()
        if _role(party, name) != view.role:
            self.open_party_details(session, party)
            return
        current = self.get_party(name)
        if current is party:
            if name == party.leader:
                self.disband_party(party)
                if_close_sub(session, MAINMODAL)
            else:
                self.leave_party(session)
                self.open_party_list(session)
        elif current is not None:
            mes(session, "You are already in a party.")
        elif name in party.applicants:
            party.applicants.remove(name)
            mes(session, "You have withdrawn your application.")
            self.open_party_details(session, party)
        elif len(party.members) >= MAX_PARTY:
            mes(session, "That party is full.")
        elif party.entered:
            mes(session, "That party has already begun their raid.")
        else:
            party.applicants.append(name)
            mes(session, "You have applied to join the party.")
            leader = self.resolve_player(party.leader)
            if leader is not None:
                mes(leader, f"{_display_name(name)} has applied to join your party.")
            self.open_party_details(session, party)

    def _leader_action(self, session, view, sub):
        party = view.party
        if sub in (DETAILS_SUB_PRESET_LOAD, DETAILS_SUB_PRESET_SAVE):
            if party.entered and sub == DETAILS_SUB_PRESET_LOAD:
                return
            slot = session.varps.get_varbit(VB_PRESET_SELECTED)
            if not 1 <= slot <= PRESET_SLOTS:
                mes(session, "Select a preset slot first.")
                return
            preset = refs.TOA_INVOCATION_PRESETS[slot - 1]
            if sub == DETAILS_SUB_PRESET_LOAD:
                party.invocations = _sanitize_invocations([session.varps.get_varp(v) for v in preset])
                _recompute_raid_level(party)
            else:
                for varp, value in zip(preset, party.invocations):
                    session.varps.set_varp(varp, value)
                _flush_varps(session)
                mes(session, f"Invocations saved to preset {slot}.")
        elif sub == DETAILS_SUB_CLEAR:
            if party.entered:
                return
            party.invocations = [0, 0, 0]
            _recompute_raid_level(party)
        elif DETAILS_KICK_BASE <= sub < DETAILS_ACCEPT_BASE:
            row = (sub - DETAILS_KICK_BASE) % MAX_PARTY
            if not _same_row(view.members, party.members, row):
                return
            if sub < DETAILS_SORT_UP_BASE:
                if row == 0:
                    self._party_action(session, view)
                    return
                self.kick_member(session, view.members[row])
            else:
                dst = row - 1 if sub < DETAILS_SORT_DOWN_BASE else row + 1
                if row == 0 or dst == 0 or not _same_row(view.members, party.members, dst):
                    return
                party.members[row], party.members[dst] = party.members[dst], party.members[row]
        elif DETAILS_ACCEPT_BASE <= sub < DETAILS_INVOC_BASE:
            row = (sub - DETAILS_ACCEPT_BASE) % MAX_PARTY
            if not _same_row(view.applicants, party.applicants, row):
                return
            self._answer_application(session, party, view.applicants[row], sub < DETAILS_DECLINE_BASE)
        elif DETAILS_INVOC_BASE <= sub <= DETAILS_MAX_SUB:
            if party.entered:
                mes(session, "Invocations cannot be changed once the raid has begun.")
                return
            if not _inv_toggle(party, sub - DETAILS_INVOC_BASE):
                return
        else:
            return
        self.open_party_details(session, party)

    def _answer_application(self, session, party, name, accept):
        target = self.resolve_player(name)
        if not accept or target is None:
            party.applicants.remove(name)
            if target is not None:
                mes(target, "Your application to join the party was declined.")
            elif accept:
                mes(session, f"{_display_name(name)} is no longer online.")
        elif party.entered or len(party.members) >= MAX_PARTY:
            mes(session, "That party has already begun their raid." if party.entered else "That party is full.")
            return
        elif self.join_party(target, party):
            mes(target, "Your application was accepted.")
        else:
            party.applicants.remove(name)
        if target is not None:
            self._refresh_details(target, party)

    def sync_party(self, party):
        for name in party.members:
            player = self.resolve_player(name)
            if player is not None:
                player.varps.set_varp(VARP_MYCONTROLLER, party.id)
                player.varps.set_varbit(VB_PARTYSTATUS, 2 if party.entered else 1)
                _flush_varps(player)

    def _build_member_string(self, username):
        """10 pipe fields for cs2 6722 / ~script6724:
        name|combat|atk|str|rng|mag|def|hp|pray|completions"""
        sess = self.resolve_player(username)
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

    def _on_preset_slot_button(self, session, op, sub):
        view = session.main_modal_data
        if not self._leader_view(session, view):
            return False
        if op == 1:
            session.varps.set_varbit(VB_PRESET_SELECTED, sub + 1)
        else:
            for varp in refs.TOA_INVOCATION_PRESETS[sub]:
                session.varps.set_varp(varp, 0)
        _flush_varps(session)
        self.open_party_details(session, view.party)

    def resolve_player(self, username):
        target = username.lower()
        for sess in self.server._players.values():
            if sess.username.lower() == target and sess.logged_in:
                return sess
        return None

    def _mes_party(self, party, text):
        for uname in party.members:
            sess = self.resolve_player(uname)
            if sess is not None:
                mes(sess, text)

    def _on_session_logout(self, session=None, **_):
        if session is None:
            return
        uname = session.username.lower()
        self.leave_party(session)
        for p in list(self._parties.values()):
            if uname in p.applicants:
                p.applicants.remove(uname)

    def reset_party_entered(self, owner_username):
        party = self.get_party(owner_username)
        if party is None or not party.entered:
            return
        party.entered = False
        self.sync_party(party)

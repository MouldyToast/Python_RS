"""Protected grouping board interactions and raid party interfaces."""
from api.config import refs
from api.config.refs import components, interfaces
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.player_output.output import _flush_varps
from api.player_output.ui_api import if_close_modals, mes
from api.script.script_dsl import on_player_login, on_player_logout
from content.raids.toa.party.toa_invocation import INVOCATIONS
from content.raids.toa.party.toa_party_manager import (
    MAX_PARTY, ToaPartyManager, VARP_MYCONTROLLER, VB_PARTYSTATUS,
)
from engine.plugin.scripts.plugin_script import PluginScript

LOC_GROUPING_OBELISK = 46068
IF_PARTYLIST    = interfaces.toa_partylist       # 772
IF_PARTYDETAILS = interfaces.toa_partydetails    # 774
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
CS2_PARTYLIST_ADDLINE   = refs.client_scripts.toa_partylist_addline      # (int line, string data14)
CS2_DETAILS_ADDMEMBER   = refs.client_scripts.toa_partydetails_addmember      # (int viewer_role, string data10)
CS2_DETAILS_ADDAPPLICANT = refs.client_scripts.toa_partydetails_addapplicant     # (string data10) — after 8 member rows
CS2_DETAILS_FINALIZE    = refs.client_scripts.toa_partydetails_finalise      # (role, completions, extra, level, tab, 0,0,0)
PRESET_SLOTS        = len(refs.TOA_INVOCATION_PRESETS)
VB_PRESET_SELECTED  = refs.varbits.toa_preset_selected
PRESET_CLICK_COMP   = components.toa_partydetails_presets_button_click
                                    # 774:98 — IF_BUTTONX,
                                    # op1=Select op2=Clear, sub=slot
EV_OP1_OP2 = (1 << 32) | (1 << 33)  # IfEvent.Op1 | IfEvent.Op2
EV_PAUSEBUTTON = 1 << 0             # IfEvent.PauseButton (dialogs.py)



class ToaPartyListScript(PluginScript):
    def __init__(self, manager: ToaPartyManager, protected_access: ProtectedAccessLauncher):
        self.manager = manager
        self.protected_access = protected_access

    def startup(self, context):
        bus = context.event_bus
        bus.subscribe_keyed("loc_op1", LOC_GROUPING_OBELISK, self.open_party_list)
        bus.subscribe_keyed("if_button", (PRESET_CLICK_COMP[0] << 16) | PRESET_CLICK_COMP[1],
                      self.on_preset_slot_button)
        on_player_login(bus, self.on_login)
        on_player_logout(bus, self.on_logout)

    def on_login(self, session, **_):
        session.current_party = session.applied_party = session.viewing_party = None
        session.current_tab = 0
        session.varps.set_varp(VARP_MYCONTROLLER, -1)
        session.varps.set_varbit(VB_PARTYSTATUS, 0)

    def on_logout(self, session, **_):
        self.manager.on_logout(session)

    def open_party_list(self, session, **_):
        if self.manager.is_live(session):
            self.protected_access.launch(session, lambda access: self.party_list_loop(session, access))

    def party_list_loop(self, player, access):
        try:
            while self.manager.is_live(player):
                player.viewing_party = None
                listed = self.populate_list(player)
                reply = yield from access.pause_button()
                if_close_modals(player)
                sub = reply.subcomponent
                if reply.component == PARTYLIST_CONTENTS:
                    if sub != 1:
                        continue
                    existing = self.manager.current_party(player)
                    if existing and existing.inside_raid:
                        mes(player, "Your party is already in the Tombs.")
                        continue
                    party = existing or self.manager.create_party(player)
                    if party is None:
                        mes(player, "The list of lobby parties is currently full.")
                        continue
                    tab = 0 if existing else 1
                elif reply.component == PARTYLIST_LIST and 0 <= sub < len(listed):
                    party = listed[sub]
                    tab = 0
                else:
                    continue
                if party not in self.manager.lobby_parties:
                    mes(player, "That party is no longer available.")
                    continue
                player.viewing_party = party
                player.current_tab = tab
                yield from self.party_details_loop(player, access, party)
        finally:
            player.viewing_party = None
            player.current_tab = 0

    def party_details_loop(self, player, access, party):
        while (self.manager.is_live(player) and player.viewing_party is party
               and party in self.manager.lobby_parties):
            self.open_party_details(player, party)
            role = self.viewing_value(player, party)
            members = tuple(party.members)
            applicants = tuple(party.applicants)
            reply = yield from access.pause_button()
            if_close_modals(player)
            if party not in self.manager.lobby_parties or player.viewing_party is not party:
                return
            sub = reply.subcomponent
            if sub == DETAILS_SUB_BACK:
                return
            # A promoted member may still be looking at a Leave button.
            if role != self.viewing_value(player, party):
                continue
            if sub == DETAILS_SUB_ACTION:
                if not self.handle_action_button(player, party):
                    return
            elif DETAILS_SUB_TAB_BASE <= sub < DETAILS_KICK_BASE:
                player.current_tab = sub - DETAILS_SUB_TAB_BASE
            elif sub == DETAILS_SUB_COMPLETIONS:
                mes(player, "Raid completions are not tracked yet.")
            elif player is party.leader and not party.inside_raid:
                self.handle_leader_button(player, party, sub, members, applicants)

    def handle_action_button(self, player, party):
        if player is party.leader:
            self.manager.remove_party(party)
            return False
        if player in party.members:
            if party.inside_raid:
                mes(player, "Your party is already in the Tombs.")
                return True
            self.manager.leave_party(player)
            return False
        if player in party.applicants:
            self.manager.withdraw_application(player)
        elif player in party.blocked_players:
            mes(player, "You have been declined by this party.")
        elif self.manager.current_party(player):
            mes(player, "You are already in a party.")
        elif self.manager.apply(player, party):
            player.current_tab = 1
            mes(player, "You have applied to join the party.")
            mes(party.leader, f"{player.username} has applied to join your party.")
        else:
            mes(player, "That party is no longer recruiting.")
        return True

    def handle_leader_button(self, player, party, sub, members, applicants):
        settings = party.settings
        if sub == DETAILS_SUB_UNBLOCK:
            party.blocked_players.clear()
        elif sub in (DETAILS_SUB_PRESET_LOAD, DETAILS_SUB_PRESET_SAVE):
            slot = player.varps.get_varbit(VB_PRESET_SELECTED)
            if not 1 <= slot <= PRESET_SLOTS:
                mes(player, "Select a preset slot first.")
                return
            preset = refs.TOA_INVOCATION_PRESETS[slot - 1]
            if sub == DETAILS_SUB_PRESET_LOAD:
                settings.load([player.varps.get_varp(varp) for varp in preset])
            else:
                for varp, value in zip(preset, settings.invocations):
                    player.varps.set_varp(varp, value)
                mes(player, f"Invocations saved to preset {slot}.")
        elif sub == DETAILS_SUB_CLEAR:
            settings.load([0, 0, 0])
        elif DETAILS_KICK_BASE <= sub < DETAILS_ACCEPT_BASE:
            if len(members) != len(party.members) or any(
                    old is not current for old, current in zip(members, party.members)):
                return
            row = (sub - DETAILS_KICK_BASE) % MAX_PARTY
            if row >= len(members):
                return
            if sub < DETAILS_SORT_UP_BASE:
                if row == 0:
                    self.manager.remove_party(party)
                    return
                self.manager.kick_member(members[row])
                return
            dst = row + (-1 if sub < DETAILS_SORT_DOWN_BASE else 1)
            if row > 0 and 0 < dst < len(members):
                party.members[row], party.members[dst] = members[dst], members[row]
        elif DETAILS_ACCEPT_BASE <= sub < DETAILS_INVOC_BASE:
            row = (sub - DETAILS_ACCEPT_BASE) % MAX_PARTY
            if row >= len(applicants) or row >= len(party.applicants):
                return
            target = applicants[row]
            if party.applicants[row] is not target:
                return
            if sub < DETAILS_DECLINE_BASE:
                if self.manager.accept_applicant(party, target):
                    mes(target, "Your application was accepted.")
            elif party.decline(target):
                target.applied_party = None
                mes(target, "Your application to join the party was declined.")
            return
        elif DETAILS_INVOC_BASE <= sub < DETAILS_INVOC_BASE + len(INVOCATIONS):
            settings.toggle(sub - DETAILS_INVOC_BASE)
        else:
            return
        self.manager.sync_party(party)

    def on_preset_slot_button(self, session, op=1, sub=-1, **_):
        party = self.manager.current_party(session)
        if (not self.manager.is_live(session) or not party or session is not party.leader or party.inside_raid
                or session.viewing_party is not party or IF_PARTYDETAILS not in session.open_modal_ifaces
                or not 0 <= sub < PRESET_SLOTS):
            return
        if op == 1:
            session.varps.set_varbit(VB_PRESET_SELECTED, sub + 1)
        elif op == 2:
            for varp in refs.TOA_INVOCATION_PRESETS[sub]:
                session.varps.set_varp(varp, 0)
        _flush_varps(session)

    def populate_list(self, session):
        """Grouping Obelisk / Back button → interface 772.  The client's
        onload hook (toa_partylist_init, cs2 6594) resets %raids_count and
        hides everything, so a full reopen is always clean."""
        from api.player_output.ui_api import (if_open_main_modal,
                                              run_client_script,
                                              if_set_events)
        party = self.manager.current_party(session)

        # "Make Party" vs "My Party" label reads %toa_mycontroller.
        session.varps.set_varp(VARP_MYCONTROLLER,
                               0 if party else -1)
        _flush_varps(session)

        if_open_main_modal(session, IF_PARTYLIST)

        # ALL 45 lines, every time: addline's finalize block (scrollbar,
        # row pausebuttons, unhiding the three control buttons) only runs
        # on line index 44.
        parties = tuple(self.manager.lobby_parties)
        for i in range(PARTYLIST_LINES):
            if i < len(parties):
                run_client_script(session, CS2_PARTYLIST_ADDLINE, i,
                                  _build_partylist_line(parties[i]))
            else:
                run_client_script(session, CS2_PARTYLIST_ADDLINE, i, "")

        # Authorize the pausebutton packets (chatmenu-style).
        if_set_events(session, PARTYLIST_CONTENTS, start=0, end=2,
                      mask=EV_PAUSEBUTTON)
        if_set_events(session, PARTYLIST_LIST, start=0,
                      end=PARTYLIST_LINES - 1, mask=EV_PAUSEBUTTON)
        return parties

    @staticmethod
    def viewing_value(player, party):
        if player is party.leader:
            return 2
        if player in party.members:
            return 1
        if player in party.applicants:
            return 3
        return 4 if player in party.blocked_players else 0

    def open_party_details(self, session, party):
        """Interface 774 for `party`.  Reopened for every refresh —
        partydetails_init (onload) is the only thing that resets
        %raids_count and clears the member list, so append-only addmember
        calls would otherwise stack rows.  The client's ~10s autorefresh
        (installed by 6729 on tab 0/1) lands in our Refresh handler and
        reopens too, giving a free live member-list update."""
        from api.player_output.ui_api import (if_open_main_modal,
                                              run_client_script,
                                              if_set_events)
        role = self.viewing_value(session, party)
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
        for applicant in party.applicants:
            run_client_script(session, CS2_DETAILS_ADDAPPLICANT,
                              _build_member_string(applicant))

        # Finalize: tabs, Back, bottom buttons (Refresh + role action:
        # 0→Apply 1→Leave 2→Disband).  Args: role, completions,
        # level_extra, raid_level, tab, then the three invocation
        # selection bitfields (invocations 0-30 / 31-61 / 62+, read by
        # proc 6755 testbit) — zeros until the invocations sitting.
        tab = session.current_tab
        run_client_script(session, CS2_DETAILS_FINALIZE,
                          role, 0, party.settings.active_invocations, party.settings.raid_level, tab,
                          party.settings.invocations[0], party.settings.invocations[1],
                          party.settings.invocations[2])

        if_set_events(session, DETAILS_PAUSEBUTTONS, start=0,
                      end=DETAILS_MAX_SUB, mask=EV_PAUSEBUTTON)
        if_set_events(session, PRESET_CLICK_COMP, start=0,
                      end=PRESET_SLOTS - 1, mask=EV_OP1_OP2)


def _build_partylist_line(party):
    """14 pipe fields for cs2 6601 / ~script632:
    leader|m2..m8|count|completions|invocations|raid_level|difficulty|age
    difficulty renders as raw text; age feeds
    ~raids_partylist_age_init (pass 0)."""
    names = [u.username for u in party.members[:MAX_PARTY]]
    names += [""] * (MAX_PARTY - len(names))
    level = party.settings.raid_level
    difficulty = ("Expert" if level >= 300
                  else "Normal" if level >= 150 else "Entry")
    return "|".join(names + [str(len(party.members)), "0",
                             str(party.settings.active_invocations),
                             str(level), difficulty, "0"])


def _build_member_string(sess):
    """10 pipe fields for cs2 6722 / ~script6724:
    name|combat|atk|str|rng|mag|def|hp|pray|completions"""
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
        sess.username, str(combat_level(stats)),
        str(lvl(STAT_ATTACK)), str(lvl(STAT_STRENGTH)),
        str(lvl(STAT_RANGED)), str(lvl(STAT_MAGIC)),
        str(lvl(STAT_DEFENCE)), str(lvl(STAT_HITPOINTS)),
        str(lvl(STAT_PRAYER)), "0",
    ])

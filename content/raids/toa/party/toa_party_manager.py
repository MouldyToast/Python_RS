"""Lobby membership, applications and raid HUD state for one world."""
from typing import Callable

from api.config import refs
from api.config.refs import components
from api.player.player import Player
from api.player.protect.protected_access import cancel_active_coroutine
from api.player_output.output import _flush_varps
from api.player_output.ui_api import if_close_modals, mes
from content.raids.toa.party.toa_lobby_party import ToaLobbyParty

VARP_MYCONTROLLER = refs.varps.toa_mycontroller
VB_PARTYSTATUS = refs.varbits.toa_client_partystatus
VB_PARTYSLOT = refs.varbits.toa_client_partyslot
VB_RAID_LEVEL = refs.varbits.toa_client_raid_level
MAX_PARTY = ToaLobbyParty.MAX_PARTY_MEMBERS
CS2_HUD_STATUSNAMES = refs.client_scripts.toa_hud_statusnames
CS2_SPEEDRUN_TIMER = refs.client_scripts.toa_speedrun_time_update
IF_RAID_HUD = refs.interfaces.toa_hud
FLOATER = components.toplevel_osrs_stretch_floater


class ToaPartyManager:
    def __init__(self, players: dict[int, Player], clock: Callable[[], int]):
        self.players = players
        self.clock = clock
        self.lobby_parties = []
        self.raids = {}

    def is_live(self, player):
        return self.players.get(player.player_index) is player and player.logged_in

    def current_party(self, player):
        party = getattr(player, "current_party", None)
        return party if party in self.lobby_parties else None

    def create_party(self, player):
        if (len(self.lobby_parties) >= ToaLobbyParty.MAX_LOBBY_PARTIES
                or not self.is_live(player) or self.current_party(player)):
            return None
        self.withdraw_application(player)
        party = ToaLobbyParty(player, self.clock())
        self.lobby_parties.append(party)
        player.current_party = party
        self.sync_party(party)
        return party

    def apply(self, player, party):
        if not self.is_live(player) or self.current_party(player) or party not in self.lobby_parties:
            return False
        self.withdraw_application(player)
        if not party.apply(player):
            return False
        player.applied_party = party
        return True

    def withdraw_application(self, player):
        previous = getattr(player, "applied_party", None)
        if previous in self.lobby_parties:
            previous.withdraw(player)
        player.applied_party = None

    def accept_applicant(self, party, target):
        if (party not in self.lobby_parties or not self.is_live(target)
                or getattr(target, "applied_party", None) is not party or not party.accept(target)):
            return False
        target.applied_party = None
        target.current_party = party
        self.sync_party(party)
        return True

    def kick_member(self, target):
        party = self.current_party(target)
        if party and party.leader is not target:
            self.leave_party(target)
            mes(target, "You have been kicked from the party.")

    def leave_party(self, player):
        party = self.current_party(player)
        if party is None:
            return
        party.members.remove(player)
        player.current_party = None
        if self.is_live(player):
            self._clear_membership(player)
        if party.members:
            self.sync_party(party)
        else:
            self.remove_party(party)

    def release_applicants(self, party):
        for applicant in party.applicants:
            applicant.applied_party = None
        party.applicants.clear()

    def remove_party(self, party):
        if party not in self.lobby_parties:
            return
        self.lobby_parties.remove(party)
        self.release_applicants(party)
        party.blocked_players.clear()
        for member in party.members:
            member.current_party = None
            if self.is_live(member):
                self._clear_membership(member)
                mes(member, "The party has been disbanded.")
        party.members.clear()
        for viewer in tuple(self.players.values()):
            if getattr(viewer, "viewing_party", None) is party:
                if self.is_live(viewer) and getattr(viewer, "active_coroutine", None):
                    if_close_modals(viewer)
                viewer.viewing_party = None

    def on_logout(self, player):
        cancel_active_coroutine(player)
        self.withdraw_application(player)
        for party in self.lobby_parties:
            if player in party.blocked_players:
                party.blocked_players.remove(player)
        self.leave_party(player)
        player.viewing_party = None
        player.current_tab = 0

    def set_party_entered(self, party, instance_id):
        party.inside_raid = True
        self.raids[instance_id] = party
        for member in party.members:
            if getattr(member, "viewing_party", None) is not None:
                if_close_modals(member)
        self.release_applicants(party)
        self.sync_party(party)

    def reset_party_entered(self, instance_id):
        party = self.raids.pop(instance_id, None)
        if party in self.lobby_parties:
            party.inside_raid = False
            self.sync_party(party)

    def room_for_party(self, party, manager):
        return next((manager.session_for_id(i) for i, active in self.raids.items()
                     if active is party), None)

    def party_for_owner(self, owner):
        return next((p for p in self.lobby_parties if p.leader.username.lower() == owner), None)

    def sync_hp_orbs(self, room, manager):
        party = self.raids.get(room.id)
        if party is None:
            members = manager._players_in(room)
        else:
            members = party.members
        states = [_hp_state(p) for p in members]
        states.extend([0] * (MAX_PARTY - len(states)))
        for member in members:
            if self.is_live(member):
                for varbit, state in zip(refs.TOA_PARTY_MEMBER_HP, states):
                    member.varps.set_varbit(varbit, state)
                _flush_varps(member)

    def sync_party(self, party):
        """Push party varbits + lobby overlay to all online members."""
        from api.player_output.ui_api import run_client_script
        status = 2 if party.inside_raid else 1
        names = [u.username for u in party.members]
        names += [""] * (MAX_PARTY - len(names))

        for idx, sess in enumerate(party.members):
            if not self.is_live(sess):
                continue
            v = sess.varps
            v.set_varp(VARP_MYCONTROLLER, 0)
            v.set_varbit(VB_PARTYSTATUS, status)
            v.set_varbit(VB_PARTYSLOT, idx + 1)
            for i in range(MAX_PARTY):
                if i < len(party.members):
                    v.set_varbit(refs.TOA_PARTY_MEMBER_HP[i], _hp_state(party.members[i]))
                    v.set_varbit(refs.TOA_PARTY_MEMBER_PRIMARY[i],
                                 1 if party.members[i] is party.leader else 0)
                else:
                    v.set_varbit(refs.TOA_PARTY_MEMBER_HP[i], 0)
                    v.set_varbit(refs.TOA_PARTY_MEMBER_PRIMARY[i], 0)
            v.set_varbit(VB_RAID_LEVEL, party.settings.raid_level)
            _flush_varps(sess)
            run_client_script(sess, CS2_HUD_STATUSNAMES, *names)


    def open_raid_hud(self, session, party=None, elapsed_ticks=0):
        """Overlay 481 in the floater slot (replaces the lobby HUD).
        Varbits must be set first — for party entry sync_party has done it;
        for solo entry we set a one-man party's worth here."""
        from api.player_output.ui_api import if_open_overlay, run_client_script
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
            names = [session.username] + [""] * (MAX_PARTY - 1)
            run_client_script(session, CS2_HUD_STATUSNAMES, *names)
        if_open_overlay(session, IF_RAID_HUD)
        # Start the raid timer (cs2 6580): elapsed game ticks, running.
        # Must come after the open — 6580 writes toa_hud:raid_timer with
        # no if_hassub guard.
        run_client_script(session, CS2_SPEEDRUN_TIMER,
                          max(0, int(elapsed_ticks)), 0)


    def _clear_membership(self, session):
        """Zero all party varbits."""
        v = session.varps
        v.set_varp(VARP_MYCONTROLLER, -1)
        v.set_varbit(VB_PARTYSTATUS, 0)
        v.set_varbit(VB_PARTYSLOT, 0)
        for i in range(MAX_PARTY):
            v.set_varbit(refs.TOA_PARTY_MEMBER_HP[i], 0)
            v.set_varbit(refs.TOA_PARTY_MEMBER_PRIMARY[i], 0)
        v.set_varbit(VB_RAID_LEVEL, 0)
        _flush_varps(session)


    def close_raid_hud(self, session):
        """Close the in-raid HUD overlay (481) in the floater slot.
        Called when the player leaves the instance — the varbits are
        stale at that point and the overlay must not persist into the
        overworld."""
        from api.player_output.ui_api import _close_sub
        _close_sub(session, *FLOATER, "toa_raid_hud")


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

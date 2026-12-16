"""A party owns the live sessions that joined it, independent of display names."""
from content.raids.toa.party.toa_party_settings import ToaPartySettings


class ToaLobbyParty:
    MAX_PARTY_MEMBERS = 8
    MAX_LOBBY_PARTIES = 45

    def __init__(self, leader, creation_cycle):
        self.members = [leader]
        self.applicants = []
        self.blocked_players = []
        self.settings = ToaPartySettings()
        self.creation_cycle = creation_cycle
        self.inside_raid = False

    @property
    def leader(self):
        return self.members[0] if self.members else None

    def is_full(self):
        return len(self.members) >= self.MAX_PARTY_MEMBERS

    def apply(self, player):
        if (self.inside_raid or self.is_full() or player in self.blocked_players
                or player in self.members or player in self.applicants):
            return False
        self.applicants.append(player)
        return True

    def withdraw(self, player):
        if player not in self.applicants:
            return False
        self.applicants.remove(player)
        return True

    def accept(self, player):
        if self.inside_raid or self.is_full() or not self.withdraw(player):
            return False
        self.members.append(player)
        return True

    def decline(self, player):
        if not self.withdraw(player):
            return False
        self.blocked_players.append(player)
        return True

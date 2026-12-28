from engine.world import same_area
from api.combat.npc_targeting import disengage


def can_target_player(player):
    return player.logged_in and player.hp > 0 and player.combat.dying_ticks < 0


class EncounterTargeting:
    def __init__(self, candidates=None, *, priority=None, retaliate=None):
        self.candidates = candidates
        self.priority = priority
        self.retaliate = retaliate
        self.attackers = set()

    def _players(self, npc):
        if self.candidates is None:
            return ()
        return tuple(p for p in self.candidates(npc) if p.cur_level == npc.level
                     and same_area(npc, p) and can_target_player(p))

    def contains(self, npc, player):
        return any(candidate is player for candidate in self._players(npc))

    def may_retaliate(self, npc, player):
        players = self._players(npc)
        return (self.retaliate is not None and any(candidate is player for candidate in players)
                and self._choose(npc, players) is None and self.retaliate(npc, player))

    def _choose(self, npc, players):
        if self.priority is None:
            return None
        return next((player for player in players if self.priority(npc, player)), None)

    def _confirmed(self, npc, player):
        return (self.retaliate is not None and player.combat.identity in self.attackers
                and self.retaliate(npc, player))

    def allows(self, npc, player):
        players = self._players(npc)
        chosen = self._choose(npc, players)
        if chosen is not None:
            return chosen is player
        return any(candidate is player for candidate in players) and self._confirmed(npc, player)

    def update(self, npc, engage_npc):
        players = self._players(npc)
        chosen = self._choose(npc, players)
        if chosen is not None:
            return engage_npc(npc, chosen)
        if npc.target_index is not None:
            current = next((p for p in players if p.combat.identity is npc.target_combat), None)
            if current is not None and self._confirmed(npc, current):
                return True
            disengage(current.combat if current is not None else None, npc)
            npc.attacking_player = -1
            npc.attacking_combat = None
        return False

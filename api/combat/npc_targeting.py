from api.combat.combat_commons import (
    COMBAT_ACTIVECOMBAT_DELAY, FACE_RESET, NPC_AGGRESSION_RANGE, NPC_MAX_RANGE,
)
from api.combat.combat_formulas.combat_formulas import combat_level
from api.npc.combat_npc_defs import _ensure_npc_hp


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
                     and p.logged_in and p.hp > 0 and p.combat.dying_ticks < 0)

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
        return False


def process_aggression(server, npc_combat, session, st, tick):
    from api.areas.multiway import in_multiway

    if st.dying_ticks >= 0 or not npc_combat.file_cards:
        return
    multi = in_multiway(session)
    if not multi and (st.target_index is not None or st.engaged_npcs
                      or st.last_combat + COMBAT_ACTIVECOMBAT_DELAY > tick):
        return

    player_level = session.player_info_state.combat_level or combat_level(session.stats)
    world = server.npc_world
    for npc in world.npcs_in_range(session.cur_x, session.cur_z, session.cur_level, NPC_AGGRESSION_RANGE):
        if npc.dead or npc.targeting is not None or npc.target_index is not None or npc.escaping:
            continue
        card = npc_combat.file_cards.get(npc.type_id)
        if not card or card.get("aggressive") is not True:
            continue
        if not npc.defn or npc.defn.vislevel <= 0 or player_level > npc.defn.vislevel * 2:
            continue
        if not multi and npc.last_combat + COMBAT_ACTIVECOMBAT_DELAY > tick:
            continue
        defs = npc_combat.get(npc.type_id)
        if outside_leash(npc, session, defs):
            continue
        engage(npc_combat, session, st, npc, defs, tick)
        if not multi:
            return


def outside_leash(npc, session, defs):
    if npc.wander_radius <= 0:
        return False
    distance = max(abs(session.cur_x - npc.spawn_x), abs(session.cur_z - npc.spawn_z))
    return distance > NPC_MAX_RANGE + defs.attack_range


def process_retaliates(server, npc_combat, session, st, tick):
    if st.dying_ticks >= 0:
        return
    for npc in st.live_engagements(server.npc_world):
        if not npc.retaliate_queue:
            continue
        pending = [(owner, due) for owner, due in npc.retaliate_queue
                   if owner is not st.identity or due > tick]
        if len(pending) == len(npc.retaliate_queue):
            continue
        npc.retaliate_queue = pending
        if (npc.target_index is not None or npc.escaping) and npc.action_delay + COMBAT_ACTIVECOMBAT_DELAY >= tick:
            continue

        if npc.targeting is not None and not npc.targeting.may_retaliate(npc, session):
            continue
        defs = npc_combat.get(npc.type_id)
        retreat = defs.retreat_hp > 0 and npc.hp <= defs.retreat_hp and npc.dark_lure_until <= tick
        engage(npc_combat, session, st, npc, defs, tick,
               escape=retreat or outside_leash(npc, session, defs))


def engage(npc_combat, session, st, npc, defs, tick, *, escape=False, explicit=False):
    npc.target_combat = st.identity
    npc.attacking_player = session.player_index
    first_swing = tick if explicit and npc.targeting is not None else tick + defs.attackrate // 2
    npc.action_delay = max(npc.action_delay, first_swing) if npc.targeting is not None else first_swing
    if escape:
        start_escape(session, st, npc)
        return
    _ensure_npc_hp(npc_combat, npc)
    npc.target_index = session.player_index
    npc.escaping = False
    npc.escape_target_index = None
    npc.blocked_ticks = 0
    if not npc.no_face_target:
        npc.face_index = session.player_index
    st.engage(npc)


def disengage(st, npc, face_reset=True):
    npc.target_index = None
    npc.target_combat = None
    npc.escaping = False
    npc.escape_target_index = None
    npc.blocked_ticks = 0
    if face_reset:
        npc.face_index = FACE_RESET
    if st is not None:
        pending = any(owner is st.identity for owner, _ in npc.retaliate_queue)
        if npc.targeting is None or npc.dead or not pending:
            st.engaged_npcs.pop(npc.index, None)


def clear_npc_player_combat(npc, st, player_index):
    identity = st.identity if st else None
    if npc.targeting is not None:
        npc.targeting.attackers.discard(identity)
    owns_target = npc.target_combat is None or npc.target_combat is identity
    if owns_target and (npc.target_index == player_index or npc.escape_target_index == player_index):
        disengage(st, npc)
    if st is not None:
        st.engaged_npcs.pop(npc.index, None)
    if owns_target and npc.attacking_player == player_index:
        npc.attacking_player = -1
    if npc.aggressive_player == player_index and (npc.aggressive_combat is None or npc.aggressive_combat is identity):
        npc.aggressive_player = -1
        npc.aggressive_combat = None
    if npc.retaliate_queue:
        npc.retaliate_queue = [entry for entry in npc.retaliate_queue if entry[0] is not identity]


def disengage_on_logout(npc_world, session):
    """Clear references to the departing player before its slot can be reused."""
    st = getattr(session, "combat", None)
    for npc in npc_world.npcs.values():
        clear_npc_player_combat(npc, st, session.player_index)
    if st is not None:
        st.engaged_npcs.clear()


def start_escape(session, st, npc):
    npc.target_index = None
    npc.escaping = True
    npc.escape_target_index = session.player_index
    npc.blocked_ticks = 0
    npc.face_index = FACE_RESET
    st.engage(npc)

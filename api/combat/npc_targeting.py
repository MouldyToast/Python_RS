from engine.world import same_area
from engine.game.npc_display import face_entity
from api.combat.combat_commons import (
    COMBAT_ACTIVECOMBAT_DELAY, FACE_RESET, NPC_AGGRESSION_RANGE, NPC_MAX_RANGE,
)
from api.combat.combat_formulas.combat_formulas import combat_level
from api.npc.combat_npc_defs import _ensure_npc_hp


def single_combat_conflict(session, npc, tick):
    """The player's protection includes the last tick. The NPC's expires on it."""
    if session.combat.under_attack_from_other(npc, tick):
        return "I'm already under attack."
    if (npc.last_combat + COMBAT_ACTIVECOMBAT_DELAY > tick
            and npc.aggressive_player >= 0
            and (npc.aggressive_player != session.player_index
                 or npc.aggressive_combat not in (None, session.combat.identity))):
        return "Someone else is fighting that."
    return None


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
    for npc in world.npcs_in_range(session.cur_x, session.cur_z, session.cur_level, NPC_AGGRESSION_RANGE,
                                   area=getattr(session, "private_area", None)):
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
    if not same_area(session, npc):
        return
    first_swing = tick if explicit and npc.targeting is not None else tick + defs.attackrate // 2
    if not escape:
        _ensure_npc_hp(npc_combat, npc)
    npc.target_combat = st.identity
    npc.attacking_player = session.player_index
    npc.attacking_combat = st.identity
    npc.action_delay = max(npc.action_delay, first_swing) if npc.targeting is not None else first_swing
    if escape:
        start_escape(session, st, npc)
        return
    npc.target_index = session.player_index
    npc.escaping = False
    npc.escape_target_index = None
    npc.blocked_ticks = 0
    if not npc.no_face_target:
        face_entity(npc, session.player_index)
    st.engage(npc)


def disengage(st, npc, face_reset=True):
    npc.target_index = None
    npc.target_combat = None
    npc.escaping = False
    npc.escape_target_index = None
    npc.blocked_ticks = 0
    if face_reset:
        face_entity(npc, FACE_RESET)
    if st is not None:
        st.release_npc(npc)


def clear_npc_player_combat(npc, st, player_index):
    identity = st.identity if st else None
    if npc.targeting is not None:
        npc.targeting.attackers.discard(identity)
    if npc.retaliate_queue:
        npc.retaliate_queue = [entry for entry in npc.retaliate_queue if entry[0] is not identity]
    owns_target = npc.target_combat is None or npc.target_combat is identity
    if owns_target and (npc.target_index == player_index or npc.escape_target_index == player_index):
        disengage(st, npc)
    elif st is not None:
        st.release_npc(npc)
    if npc.attacking_player == player_index and npc.attacking_combat in (None, identity):
        npc.attacking_player = -1
        npc.attacking_combat = None
    if npc.aggressive_player == player_index and npc.aggressive_combat in (None, identity):
        npc.aggressive_player = -1
        npc.aggressive_combat = None


def disengage_on_logout(npc_world, session):
    """Clear references to the departing player before its slot can be reused."""
    st = getattr(session, "combat", None)
    if st is None:
        return
    for index, life in st.npc_contacts.items():
        npc = npc_world.get(index)
        if npc is not None and npc.life_id == life:
            clear_npc_player_combat(npc, st, session.player_index)
    st.npc_contacts.clear()
    st.engaged_npcs.clear()


def start_escape(session, st, npc):
    npc.target_index = None
    npc.escaping = True
    npc.escape_target_index = session.player_index
    npc.blocked_ticks = 0
    face_entity(npc, FACE_RESET)
    st.engage(npc)

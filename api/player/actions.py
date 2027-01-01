from api.combat.combat_commons import cancel
from api.player_output.output import _send_player_spotanim
from api.player_output.ui_api import if_close
from engine.game.movement import clear_route
from engine.interact.interaction_state import clear_follow, clear_interaction


def cancel_target(session):
    session.interaction = None
    cancel(session)


def cancel_approach(session):
    """Discard a queued operation and its route without changing combat or follow."""
    generation = getattr(session.interaction, "route_generation", None)
    session.interaction = None
    if getattr(session, "target_x", -1) >= 0 and (
            generation is None or generation == getattr(session, "route_generation", 0)):
        clear_route(session)


def stop_follow(session):
    clear_follow(session)
    if session.target_x >= 0:
        clear_route(session)


def current_npc_target(session):
    interaction = session.interaction
    if interaction is None or interaction.kind != "npc":
        return None
    npc = interaction.pathing_target
    if (npc is not None and npc.index == session.combat.target_index
            and interaction.target_is_present and interaction.target_is_present()):
        return npc
    return None


def cancel_npc_target(session, npc):
    interaction = getattr(session, "interaction", None)
    approaching = interaction is not None and interaction.pathing_target is npc
    if approaching:
        cancel_approach(session)
    combat = getattr(session, "combat", None)
    if combat is not None and combat.target_index == npc.index:
        cancel(session)
    elif approaching:
        session.player_info_state.set_face_entity(-1)


def clear_pending_action(session, bus):
    if_close(session, bus)
    clear_interaction(session)


def replace_action(session, bus, *, discard_retaliation=False):
    clear_pending_action(session, bus)
    cancel(session)
    if discard_retaliation and (combat := getattr(session, "combat", None)) is not None:
        combat.player_retaliate_queue = []


def stop_action(session, bus, *, reset_animation=False):
    replace_action(session, bus)
    session.player_info_state.set_face_entity(-1)
    clear_route(session)
    if reset_animation:
        session.player_info_state.set_sequence(-1)
        _send_player_spotanim(session, -1)

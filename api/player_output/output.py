"""Player output helpers for gameplay and observer broadcasts."""

__all__ = [
    "clear_map_flag",
    "_flush_varps",
    "_msg",
    "_play_npc_anim",
    "_play_player_anim",
    "_send",
    "_send_inv",
    "_send_inv_partial",
    "_send_inv_stop",
    "_send_npc_spotanim",
    "_send_player_spotanim",
    "_send_proj_anim",
    "_broadcast_proj_anim",
    "_synth_sound",
]

from engine.world import current_world, same_area
import logging
from engine.game.npc_display import show_sequence
from api.combat.combat_commons import ANIM_PRIO_DEFEND
from net.session_output import send as _send

from net import player_codecs as player_packets
from net import effect_codecs as effects
from net.social_codecs import game_message_packets
from net.protocol import encode_inv_full, encode_inv_partial, encode_inv_stop
from engine.game.proj_types import ProjAnim

logger = logging.getLogger("rsprox.output")


def clear_map_flag(session):
    """Send SET_MAP_FLAG_V2 RESET - clears the minimap destination flag.

    Mirrors OpenRune clearMapFlag() → SetMapFlagV2.RESET.  The client
    manages its own minimap flag on click; only this server packet can
    clear or move it.  Wire: p4(-1) = CoordGrid.INVALID."""
    _send(session, *player_packets.reset_map_flag(), "SET_MAP_FLAG_V2 RESET")


def _send_inv(session, inv_id, slots, other=False):
    _send(session, *encode_inv_full(inv_id, slots, other))


def _send_inv_partial(session, inv_id, inv, slots, other=False):
    _send(session, *encode_inv_partial(inv_id, inv, slots, other))


def _send_inv_stop(session, inv_id):
    _send(session, *encode_inv_stop(inv_id))


# ===========================================================================
# Send helpers moved verbatim from combat_core.py (S3 chunk A)
# ===========================================================================

def _msg(session, text):
    """Send a chatbox line, preserving packet order for long text."""
    for packet in game_message_packets(text):
        _send(session, *packet, "MESSAGE_GAME")


def _synth_sound(session, synth_id, loops=1, delay=0):
    """SYNTH_SOUND (5B) - rsprot SynthSoundEncoder."""
    if synth_id is None:
        return
    _send(session, *effects.synth_sound(synth_id, loops, delay),
          f"SYNTH_SOUND({synth_id})")


def _flush_varps(session):
    for prot, payload, desc in session.varps.flush_changed():
        _send(session, prot, payload, desc)


def _observers_of(x, z, level, *, sessions=None, source=None):
    if sessions is None:
        sessions = current_world()._players
    if not sessions:
        return ()
    zone_x, zone_z = x >> 3, z >> 3
    observers = []
    for observer in sessions.values():
        if not same_area(source, observer) or not getattr(observer, "fully_ready", False):
            continue
        if observer.packet_writer is None or observer.cur_level != level:
            continue
        build_zone_x = (observer.build_center_x >> 3) - 6
        build_zone_z = (observer.build_center_z >> 3) - 6
        if (build_zone_x <= zone_x < build_zone_x + 13
                and build_zone_z <= zone_z < build_zone_z + 13):
            observers.append(observer)
    return observers


def _area_sound_at(session, synth_id, radius, delay=0, *, target=None, exclude_actor=False):
    """Play a radius-limited sound at the actor or target tile."""
    if target is None:
        x, z, level = session.cur_x, session.cur_z, session.cur_level
    else:
        x, z, level = target.cur_x, target.cur_z, target.level
    viewers = _observers_of(x, z, level, source=session) or (session,)
    if exclude_actor:
        viewers = (viewer for viewer in viewers if viewer is not session)
    current_world().zone_updates.queue_sound(x, z, level, synth_id, viewers, radius, delay=delay,
                                            area=getattr(session, "private_area", None))


def _send_proj_anim(session, travel_spot, cfg, end_time,
                    src_index, src_x, src_z, dst_index, dst_x, dst_z,
                    level=0):
    projectile = ProjAnim.from_type(
        cfg,
        spotanim=travel_spot,
        end_time=end_time,
        source_index=src_index,
        target_index=dst_index,
        start_coord=(level, src_x, src_z),
        end_coord=(level, dst_x, dst_z),
    )
    _broadcast_proj_anim(session, projectile)


def _send_deck_effect(session, deck, level, packets):
    from net.session_codecs import root_world, set_active_world
    from api.sailing.boat_manager import can_see_boat

    for viewer in current_world()._players.values() or (session,):
        if getattr(viewer, "packet_writer", None) is None:
            continue
        if not getattr(viewer, "fully_ready", False) and viewer is not session:
            continue
        ride = getattr(viewer, "worldentity_ride", None)
        tracker = getattr(viewer, "we_tracker", None)
        aboard = ride and ride[0] == deck.we_index
        tracked = tracker and tracker.allocations.get(deck.we_index) is deck.allocation
        if not (aboard or tracked) or not can_see_boat(viewer, deck):
            continue
        _send(viewer, *set_active_world(deck.we_index, level), "SET_ACTIVE_WORLD(effect)")
        for packet, payload, description in packets:
            _send(viewer, packet, payload, description)
        _send(viewer, *root_world(ride[3] if ride else viewer.cur_level), "SET_ACTIVE_WORLD(root)")


def _broadcast_proj_anim(session, projectile, *, target=None):
    """Broadcast PROJANIM_SPECIFIC_V5 to observers of the launch tile."""

    if target is not None and not same_area(session, target):
        return
    packet, payload = effects.projectile(projectile)
    level, src_x, src_z = projectile.start_coord
    from api.sailing.boat_manager import boat_at
    deck = boat_at(src_x, src_z)
    if deck is None:
        level, dst_x, dst_z = projectile.end_coord
        deck = boat_at(dst_x, dst_z)
    if deck is not None:
        _send_deck_effect(session, deck, level, [(packet, payload, f"PROJANIM(spot {projectile.spotanim})")])
        return
    observers = _observers_of(src_x, src_z, level, source=session)
    recipients = observers or (session,)
    if target is not None:
        from engine.game.projectile import visible_to

        recipients = (observer for observer in recipients if visible_to(observer, projectile, target))
    for observer in recipients:
        _send(observer, packet, payload,
              f"PROJANIM(spot {projectile.spotanim})")


def _send_npc_spotanim(session, npc_index, spot_id, height=0, delay=0,
                       slot=0):
    """NPC_SPOTANIM_SPECIFIC_V2 (9B) - broadcast to every
    session in visual range, anchored on the acting session's tile
    (the NPC is within combat range of it at every call site).
    `slot` selects which of the client's 256 spotanim slots to write;
    two spotanims on different slots render simultaneously."""
    packet, payload = effects.npc_spot(npc_index, spot_id, height, delay, slot)
    from api.sailing.boat_manager import boat_at
    deck = boat_at(session.cur_x, session.cur_z)
    if deck is not None:
        _send_deck_effect(session, deck, session.cur_level, [(packet, payload, f"NPC_SPOTANIM({spot_id} npc {npc_index})")])
        return
    for s in (_observers_of(session.cur_x, session.cur_z,
                            session.cur_level, source=session)
              or (session,)):
        _send(s, packet, payload,
              f"NPC_SPOTANIM({spot_id} npc {npc_index})")


def _send_player_spotanim(session, spot_id, height=0, delay=0, slot=0):
    """PLAYER_SPOTANIM_SPECIFIC_V2 (9B) - spotanim ON
    `session`'s player, broadcast to every session in visual range.
    `slot` selects which of the client's 256 spotanim slots to write;
    two spotanims on different slots render simultaneously."""
    packet, payload = effects.player_spot(session.player_index, spot_id, height, delay, slot)
    from api.sailing.boat_manager import boat_at
    deck = boat_at(session.cur_x, session.cur_z)
    if deck is not None:
        _send_deck_effect(session, deck, session.cur_level, [(packet, payload, f"PLAYER_SPOTANIM({spot_id})")])
        return
    for s in (_observers_of(session.cur_x, session.cur_z,
                            session.cur_level, source=session)
              or (session,)):
        _send(s, packet, payload,
              f"PLAYER_SPOTANIM({spot_id})")


def _play_player_anim(session, st, seq_id, prio, delay=0):
    """Set the player's animation for this tick.

    A block pose must not replace a protected movement's active sequence.
    Damage still lands. Other writes keep the normal last-write ordering.
    """
    state = session.player_info_state
    if prio == ANIM_PRIO_DEFEND:
        movement = getattr(session, "_movement_script", None)
        if (movement is not None and movement.protected and movement.animation is not None
                and state.last_sequence is movement.animation):
            return
    state.set_sequence(seq_id, delay)


def _play_npc_anim(st, npc, seq_id, prio, delay=0):
    """Apply sequence priority on the NPC so all players share it."""
    if prio >= npc.anim_priority:
        npc.anim_priority = prio
        show_sequence(npc, seq_id, delay)

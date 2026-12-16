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
    "_send_map_anim",
    "_send_proj_anim",
    "_broadcast_proj_anim",
    "_synth_sound",
]

import logging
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


# The game server supplies its live player registry at startup.
_SESSIONS = None


def _observers_of(x, z, level):
    """Find ready sessions whose build area covers the tile on this plane."""
    if _SESSIONS is None:
        return ()
    zone_x, zone_z = x >> 3, z >> 3
    observers = []
    for observer in _SESSIONS.values():
        if not getattr(observer, "fully_ready", False):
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
    from engine.game.loc_world import _send_sound_area_to

    if target is None:
        x, z, level = session.cur_x, session.cur_z, session.cur_level
    else:
        x, z, level = target.cur_x, target.cur_z, target.level
    broadcast_radius = max(15, radius + 1)
    for observer in _observers_of(x, z, level) or (session,):
        if exclude_actor and observer is session:
            continue
        if getattr(observer, "cur_level", level) != level:
            continue
        if max(abs(observer.cur_x - x), abs(observer.cur_z - z)) <= broadcast_radius:
            _send_sound_area_to(observer, synth_id, x, z, level,
                                range_tiles=radius, delay=delay, drop_off=0)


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

    for viewer in _SESSIONS.values() if _SESSIONS is not None else (session,):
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
    observers = _observers_of(src_x, src_z, session.cur_level)
    recipients = observers or (session,)
    if target is not None:
        from engine.game.projectile import visible_to

        recipients = (observer for observer in recipients if visible_to(observer, projectile, target))
    for observer in recipients:
        _send(observer, packet, payload,
              f"PROJANIM(spot {projectile.spotanim})")


def _send_map_anim(session, spot_id, x, z, height=0, delay=0):
    """MAP_ANIM_SPECIFIC (8B) - spotanim anchored on a TILE
    (telegrab catch, splash-on-ground, ...). Broadcast to every
    session whose build area contains the tile on the acting session's
    plane. The coordinate is BUILD-AREA-relative and therefore
    packed PER OBSERVER (CoordInBuildArea.packedMedium:
    (x&0xF8)<<16 | (z&0xF8)<<8 | (x&7)<<4 | (z&7)); the build-area
    origin is 6 zones back from build_center - the _observers_of
    contract."""
    from api.sailing.boat_manager import boat_at
    deck = boat_at(x, z)
    if deck is not None:
        from net.zone_codecs import map_anim, partial_header
        _send_deck_effect(session, deck, session.cur_level, [
            (*partial_header(deck.region.base_x, deck.region.base_z, x, z, session.cur_level), "WE_ZONE_HDR(effect)"),
            (*map_anim(x, z, spot_id, height, delay), f"MAP_ANIM(spot {spot_id})"),
        ])
        return
    for s in (_observers_of(x, z, session.cur_level) or (session,)):
        bx = x - ((((s.build_center_x >> 3) - 6) << 3))
        bz = z - ((((s.build_center_z >> 3) - 6) << 3))
        if not (0 <= bx < 104 and 0 <= bz < 104):
            continue
        _send(s, *effects.map_anim(spot_id, bx, bz, height, delay),
              f"MAP_ANIM(spot {spot_id})")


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
                            session.cur_level)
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
                            session.cur_level)
              or (session,)):
        _send(s, packet, payload,
              f"PLAYER_SPOTANIM({spot_id})")


def _play_player_anim(session, st, seq_id, prio, delay=0):
    """Set the player's animation for this tick.

    rsmod: last write wins - npcMain runs before playerMain, so
    the player's attack anim naturally overwrites any defend anim
    the NPC set earlier in the same tick.  The `prio` parameter is
    kept for the caller signature but no longer gates the call.
    """
    session.player_info_state.set_sequence(seq_id, delay)


def _play_npc_anim(st, npc, seq_id, prio, delay=0):
    """Apply sequence priority on the NPC so all players share it."""
    if prio >= npc.anim_priority:
        npc.anim_priority = prio
        npc.anim_id = seq_id
        npc.anim_delay = delay

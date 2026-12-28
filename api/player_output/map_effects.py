"""Tile effects for world observers, boat decks and explicit room audiences."""

from api.player_output.output import _observers_of, _send_deck_effect
from net import effect_codecs
from net.session_output import send


def spotanim_map(session, spot_id, x, z, height=0, delay=0):
    from api.sailing.boat_manager import boat_at
    deck = boat_at(x, z)
    if deck is not None:
        from net.zone_codecs import map_anim, partial_header
        _send_deck_effect(session, deck, session.cur_level, [
            (*partial_header(deck.region.base_x, deck.region.base_z, x, z, session.cur_level), "WE_ZONE_HDR(effect)"),
            (*map_anim(x, z, spot_id, height, delay), f"MAP_ANIM(spot {spot_id})"),
        ])
        return
    viewers = _observers_of(x, z, session.cur_level, source=session) or (session,)
    spotanim_map_for(viewers, spot_id, x, z, session.cur_level, height=height, delay=delay)


def spotanim_map_for(viewers, spot_id, x, z, level, *, height=0, delay=0):
    """Encode a world tile relative to each viewer's current build area."""
    for player in viewers:
        if player.cur_level != level:
            continue
        bx = x - (((player.build_center_x >> 3) - 6) << 3)
        bz = z - (((player.build_center_z >> 3) - 6) << 3)
        if 0 <= bx < 104 and 0 <= bz < 104:
            packet = effect_codecs.map_anim(spot_id, bx, bz, height, delay)
            send(player, *packet, f"MAP_ANIM(spot {spot_id})")

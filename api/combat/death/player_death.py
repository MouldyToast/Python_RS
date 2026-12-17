__all__ = [
    "finish_death",
    "player_death",
    "process_dying",
]

import logging

from api.combat.combat_commons import (
    ANIM_PRIO_DEATH, PLAYER_DEATH_ANIM_DELAY, PLAYER_DEATH_FINISH_DELAY,
    SEQ_HUMAN_DEATH, cancel,
)
from api.combat.combat_scripts.combat_nvp import clear_npc_player_combat
from api.config.refs import varbits
from api.player_output.output import _msg, _play_player_anim, _send
from api.stats.stats import send_stat

JINGLE_DEATH_2 = 90
DEATH_RESPAWN_X = 3221
DEATH_RESPAWN_Z = 3218

logger = logging.getLogger("rsprox.combat")


def player_death(session, st):
    st.dying_ticks = 0
    session.varps.set_varbit(varbits.vengeance_rebound, 0)
    cancel(session)
    from engine.game.movement import clear_route
    clear_route(session)
    session.interaction = None
    st.pending_hits = []
    st.incoming_hits = []
    st.player_retaliate_queue = []
    logger.info(f"[{session.username}] death sequence started "
                f"(anim tick +{PLAYER_DEATH_ANIM_DELAY}, respawn "
                f"tick +{PLAYER_DEATH_FINISH_DELAY})")


def process_dying(server, session, st):
    st.dying_ticks += 1
    if st.dying_ticks == PLAYER_DEATH_ANIM_DELAY:
        _play_player_anim(session, st, SEQ_HUMAN_DEATH, ANIM_PRIO_DEATH)
    elif st.dying_ticks >= PLAYER_DEATH_FINISH_DELAY:
        finish_death(server, session, st)


def finish_death(server, session, st):
    from engine.game.movement import telejump
    from net.effect_codecs import midi_jingle

    bus = getattr(server, "bus", None)
    if bus is not None:
        bus.publish_unbound("player_death_finish", session=session)
    for idx in list(st.engaged_npcs):
        npc = server.npc_world.get(idx)
        if npc is not None:
            clear_npc_player_combat(npc, st, session.player_index)
    st.engaged_npcs.clear()
    st.incoming_hits = []
    st.player_retaliate_queue = []
    _send(session, *midi_jingle(JINGLE_DEATH_2),
          f"MIDI_JINGLE(death_jingle_2={JINGLE_DEATH_2})")
    _msg(session, "Oh dear, you are dead!")
    telejump(session, DEATH_RESPAWN_X, DEATH_RESPAWN_Z, session.spawn_level)
    session.player_info_state.set_sequence(-1)
    session.hp = session.max_hp
    for stat_id in session.stats:
        send_stat(session, stat_id)
    st.dying_ticks = -1
    logger.info(f"[{session.username}] respawned at "
                f"({DEATH_RESPAWN_X},{DEATH_RESPAWN_Z}), "
                f"hp {session.hp}/{session.max_hp}")

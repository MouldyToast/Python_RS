__all__ = [
    "finish_death",
    "player_death",
    "process_dying",
]

from api.combat.combat_commons import (
    ANIM_PRIO_DEATH, PLAYER_DEATH_ANIM_DELAY, PLAYER_DEATH_FINISH_DELAY,
    SEQ_HUMAN_DEATH, cancel,
)
from api.combat.npc_targeting import clear_npc_player_combat
from api.config.refs import varbits
from api.instances.instance_manager import get_instance_manager
from api.player_output.output import _msg, _play_player_anim, _send
from api.player_output.ui_api import clear_chat_dialog, close_modals
from api.skills.production_task import interrupt
from api.stats.stats import send_stat, set_run_energy
from engine.interact.interaction_state import clear_interaction

JINGLE_DEATH_2 = 90
DEATH_RESPAWN_X = 3221
DEATH_RESPAWN_Z = 3218


def player_death(session, st):
    if st.dying_ticks >= 0:
        return
    st.dying_ticks = 0
    interrupt(session)
    clear_chat_dialog(session)
    if getattr(session, "open_modal_ifaces", None):
        close_modals(session)
    manager = get_instance_manager()
    instance = manager.session_for_player(session) if manager else None
    if instance and instance.death_override:
        st.death_override = instance.death_override(instance, session)
    session.varps.set_varbit(varbits.vengeance_rebound, 0)
    cancel(session)
    from engine.game.movement import clear_route
    clear_route(session)
    clear_interaction(session)
    st.pending_hits = []
    st.incoming_hits = []
    st.player_retaliate_queue = []


def process_dying(server, session, st):
    st.dying_ticks += 1
    if st.dying_ticks == PLAYER_DEATH_ANIM_DELAY:
        _play_player_anim(session, st, SEQ_HUMAN_DEATH, ANIM_PRIO_DEATH)
    delay = st.death_override[0] if st.death_override else PLAYER_DEATH_FINISH_DELAY
    if st.dying_ticks >= delay:
        finish_death(server, session, st)


def finish_death(server, session, st):
    from engine.game.movement import telejump
    from net.effect_codecs import midi_jingle

    bus = getattr(server, "bus", None)
    if bus is not None:
        bus.publish_unbound("player_death_finish", session=session)
    for npc in st.live_engagements(server.npc_world):
        clear_npc_player_combat(npc, st, session.player_index)
    st.engaged_npcs.clear()
    st.incoming_hits = []
    st.player_retaliate_queue = []
    session.player_info_state.set_sequence(-1)
    override = st.death_override
    st.death_override = None
    st.dying_ticks = -1
    set_run_energy(session, 100)
    if override:
        _, respawn = override
        respawn()
        return

    _send(session, *midi_jingle(JINGLE_DEATH_2),
          f"MIDI_JINGLE(death_jingle_2={JINGLE_DEATH_2})")
    _msg(session, "Oh dear, you are dead!")
    telejump(session, DEATH_RESPAWN_X, DEATH_RESPAWN_Z, session.spawn_level)
    session.hp = session.max_hp
    for stat_id in session.stats:
        send_stat(session, stat_id)

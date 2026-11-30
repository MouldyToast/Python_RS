"""
player_death.py — player death sequence (rsmod api/death:
PlayerDeath.kt + PlayerDeathScript.kt).

Extracted from combat_nvp.py (combat decomposition, Extraction 2):
player_death, process_dying, finish_death — leading underscores
dropped as these are now public API.

The chain: a landing NPC hit that zeroes hp calls player_death (from
api/combat/hit/player_hit_processor, and directly from consumables /
poison / ToA hazards); combat.py::process_tick calls process_dying
each tick while st.dying_ticks >= 0 (rsmod deathSequence timeline:
delay(2) -> anim(human_death) -> delay(4) -> finish); finish_death
runs the respawn.

Cross-group calls:
  finish_death → _npc_disengage (combat_scripts.combat_nvp) — death
  tells the engaged NPCs to stop fighting. One-directional (death →
  nvp), no cycle.
"""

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
from api.combat.combat_scripts.combat_nvp import _npc_disengage
from api.player_output.output import _msg, _play_player_anim, _send
from api.stats.stats import STAT_HITPOINTS

# Player death respawn (rsmod PlayerDeath.kt):
JINGLE_DEATH_2 = 90
DEATH_RESPAWN_X = 3221
DEATH_RESPAWN_Z = 3218

logger = logging.getLogger("rsprox.combat")


def player_death(session, st):
    """Start the real death sequence (rsmod PlayerDeath.kt
    deathSequence, read in full): stopAction NOW, then the tick
    countdown in process_dying plays the anim at +2 and finishes
    at +6. In-flight NPC hits drop immediately (the dying player
    can't be hit) and the retaliate queue clears; engaged NPCs
    formally disengage at the finish stage (the dying guards stop
    their swings in the meantime)."""
    st.dying_ticks = 0
    # stopAction() — cancel target/route/interaction. cancel() does
    # NOT clear session.interaction (types.py), so the explicit clear
    # is load-bearing: it kills any live loc/obj/attack interaction.
    cancel(session)
    from engine.game.movement import clear_route
    clear_route(session)
    session.interaction = None
    st.pending_hits = []            # own swings in flight fizzle too
    st.incoming_hits = []           # in-flight NPC hits drop
    st.player_retaliate_queue = []
    # R4: retaliate_queue moved to npc entity; cleared by engaged sweep
    logger.info(f"[{session.username}] death sequence started "
                f"(anim tick +{PLAYER_DEATH_ANIM_DELAY}, respawn "
                f"tick +{PLAYER_DEATH_FINISH_DELAY})")


def process_dying(server, session, st):
    """Tick the death countdown (rsmod deathSequence timeline:
    delay(2) -> anim(human_death) -> delay(4) -> finish)."""
    st.dying_ticks += 1
    if st.dying_ticks == PLAYER_DEATH_ANIM_DELAY:
        _play_player_anim(session, st, SEQ_HUMAN_DEATH,
                               ANIM_PRIO_DEATH)
    elif st.dying_ticks >= PLAYER_DEATH_FINISH_DELAY:
        finish_death(server, session, st)


def finish_death(server, session, st):
    """The rsmod finish stage, in deathSequence order: clear combat
    queues + engaged sweep, death jingle, 'Oh dear, you are dead!',
    telejump to Lumbridge, reset anim, statRestoreAll."""
    from engine.game.movement import telejump
    from api.stats.stats import _send_stat
    from net.packet_framing import JagBuf
    from net.protocol_defs_r239 import ServerProt
    # Pet dismiss — must fire before the telejump/respawn so the
    # follower NPC is cleaned up at the death location.
    _bus = getattr(server, "bus", None)
    if _bus is not None:
        _bus.publish_unbound("player_death_finish", session=session)
    # combatClearQueue + engaged sweep (the placeholder's disengage
    # logic, now at its rsmod-correct point in the timeline)
    for idx in list(st.engaged_npcs):
        npc = server.npc_world.get(idx)
        if npc is not None:
            npc.retaliate_queue = []    # R4: clear NPC-side queue
            _npc_disengage(st, npc)
    st.engaged_npcs.clear()
    st.incoming_hits = []
    st.player_retaliate_queue = []
    # midiJingle(death_jingle_2) — rsprot MidiJingleEncoder:
    # p3(lengthInMillis) + p2Alt3(id); the length field is unused by
    # the client (rsprot MidiJingle.kt doc) — send 0.
    buf = JagBuf(capacity=5)
    buf.p1(0)                       # p3(0) = three zero bytes
    buf.p2(0)
    buf.p2_alt3(JINGLE_DEATH_2)
    _send(session, ServerProt.MIDI_JINGLE, buf.to_bytes(),
          f"MIDI_JINGLE(death_jingle_2={JINGLE_DEATH_2})")
    _msg(session, "Oh dear, you are dead!")
    # telejump(respawn) — GPI teleport block + route/target/combat-target
    # reset; the tick loop's edge check fires REBUILD_NORMAL_V2 automatically.
    telejump(session, DEATH_RESPAWN_X, DEATH_RESPAWN_Z, session.spawn_level)
    # resetAnim — SEQUENCE ext-info with seq -1 clears the death pose
    session.player_info_state.set_sequence(-1)
    # statRestoreAll: every stat back to base, hp to max, resend.
    session.hp = session.max_hp
    for stat_id, (level, centi) in session.stats.items():
        if stat_id == STAT_HITPOINTS:
            _send_stat(session, stat_id, session.hp, centi // 100)
        else:
            _send_stat(session, stat_id, level, centi // 100)
    st.dying_ticks = -1
    logger.info(f"[{session.username}] respawned at "
                f"({DEATH_RESPAWN_X},{DEATH_RESPAWN_Z}), "
                f"hp {session.hp}/{session.max_hp}")

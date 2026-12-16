"""NPC death animation, killer hooks, despawn and the final npc_death event."""

__all__ = [
    "process_deaths",
    "start_death",
]

import logging

from api.combat.combat_commons import ANIM_PRIO_DEATH, FACE_RESET
from api.combat.combat_scripts.combat_nvp import _npc_disengage
from api.death.npc_death_kill_hook import NpcDeathKillContext
from engine.map.coord_grid import CoordGrid
from api.player_output.output import _play_npc_anim, _synth_sound

logger = logging.getLogger("rsprox.combat")


def start_death(npc_combat, seq_durations, session, st, npc, defs, encounters):
    """rsmod NpcDeath.kt: hide ops (dead flag covers targeting),
    play the death seq, wait its tick duration, then drop + despawn.
    The death anim outranks any attack/defend anim queued this tick
    (ANIM_PRIO_DEATH), and the NPC leaves combat on both sides."""
    npc.dead = True
    # Sitting 4 - drop any boss encounter so a respawned NPC starts
    # clean in its first phase (OpenRune NpcStateEvents.Respawn ->
    # resetBoss; our Npc object persists across respawn, so death is
    # the reset point).
    if encounters is not None:
        encounters.remove(npc.slot_id)
    _play_npc_anim(st, npc, defs.death_anim, ANIM_PRIO_DEATH)
    if session is not None:
        _synth_sound(session, defs.death_sound)
    ticks = seq_durations.get(defs.death_anim)
    st.deaths.append([npc, ticks])
    if session is not None and st.target_index == npc.slot_id:
        st.target_index = None
        session.player_info_state.set_face_entity(FACE_RESET)
    _npc_disengage(st, npc, face_reset=False)  # avatar despawns
    source_name = getattr(session, "username", "world")
    logger.info(f"[{source_name}] {npc.name} dies "
                f"(death anim {defs.death_anim}, {ticks} ticks, "
                f"drop obj {defs.drop_obj}, "
                f"respawn {defs.respawn_ticks} ticks)")


def process_deaths(server, npc_combat, session, st):
    remaining = []
    for entry in st.deaths:
        entry[1] -= 1
        if entry[1] > 0:
            remaining.append(entry)
            continue
        npc = entry[0]
        defs = npc_combat.get(npc.type_id)
        if session is not None and hasattr(server, "npc_death_hooks"):
            coords = CoordGrid.from_coords(npc.cur_x, npc.cur_z, npc.level)
            context = NpcDeathKillContext(session, npc, defs, coords)
            server.npc_death_hooks.on_kill(context)
        server.npc_world.despawn(npc, defs.respawn_ticks)
        # npc_death - death finalized (drops spawned, despawn queued).
        # Instance and slayer subscribers observe the finalized death.
        bus = getattr(server, "bus", None)
        if bus is not None:
            bus.publish_unbound("npc_death", npc=npc,
                                killer_session=session)
    st.deaths = remaining

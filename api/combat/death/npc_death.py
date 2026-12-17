__all__ = [
    "process_deaths",
    "start_death",
]

import logging
from weakref import ref

from api.combat.combat_commons import ANIM_PRIO_DEATH, FACE_RESET
from api.combat.combat_scripts.combat_nvp import _npc_disengage
from api.combat.death.npc_death_hooks import NpcDeathKillContext
from api.player_output.output import _play_npc_anim, _synth_sound

logger = logging.getLogger("rsprox.combat")


def start_death(seq_durations, session, st, npc, defs):
    from api.bosses.runtime.encounter_registry import encounter_registry

    npc.dead = True
    npc.death_ticks = seq_durations.get(defs.death_anim)
    npc.killer_ref = ref(session) if session is not None else None
    encounter_registry.remove(npc.index)
    _play_npc_anim(st, npc, defs.death_anim, ANIM_PRIO_DEATH)
    if session is not None:
        _synth_sound(session, defs.death_sound)
        if st.target_index == npc.index:
            st.target_index = None
            session.player_info_state.set_face_entity(FACE_RESET)
    _npc_disengage(st, npc, face_reset=False)


def process_deaths(server, npc_combat, sessions, finished_deaths):
    for npc in finished_deaths:
        if server.npc_world.get(npc.index) is not npc:
            continue
        killer = npc.killer_ref() if npc.killer_ref else None
        npc.killer_ref = None
        if killer is not None and (not killer.logged_in or killer not in sessions):
            killer = None
        defs = npc_combat.get(npc.type_id)
        try:
            if killer is not None and hasattr(server, "npc_death_hooks"):
                context = NpcDeathKillContext(killer, npc, defs, (npc.cur_x, npc.cur_z))
                server.npc_death_hooks.on_kill(context)
        except Exception:
            logger.exception("NPC kill hook failed for %s", npc.index)
        server.npc_world.despawn(npc, defs.respawn_ticks)
        if server.bus is not None:
            try:
                server.bus.publish_unbound("npc_death", npc=npc, killer_session=killer)
            except Exception:
                logger.exception("NPC death event failed for %s", npc.index)

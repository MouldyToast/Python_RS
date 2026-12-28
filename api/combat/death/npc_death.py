__all__ = [
    "process_deaths",
    "start_death",
]

from engine.world import same_area
import logging
from weakref import ref

from engine.game.npc_activity import mark_pending
from api.combat.combat_commons import ANIM_PRIO_DEATH
from api.player.actions import cancel_npc_target
from api.combat.npc_targeting import disengage
from api.combat.death.npc_death_hooks import NpcDeathKillContext
from api.player_output.output import _play_npc_anim, _synth_sound

logger = logging.getLogger("rsprox.combat")


def start_death(seq_durations, session, st, npc, defs):
    from engine.world import current_world

    mark_pending(npc)
    npc.dead = True
    npc.death_ticks = seq_durations.get(defs.death_anim)
    npc.killer_ref = ref(session) if session is not None else None
    current_world().encounters.end(npc)
    _play_npc_anim(st, npc, defs.death_anim, ANIM_PRIO_DEATH)
    if session is not None:
        _synth_sound(session, defs.death_sound)
        cancel_npc_target(session, npc)
    disengage(st, npc, face_reset=False)


def process_deaths(server, npc_combat, sessions, finished_deaths):
    for npc in finished_deaths:
        if server.npc_world.get(npc.index) is not npc:
            continue
        killer = npc.killer_ref() if npc.killer_ref else None
        npc.killer_ref = None
        if killer is not None and (not killer.logged_in or killer not in sessions or not same_area(killer, npc)):
            killer = None
        defs = npc_combat.get(npc.type_id)
        try:
            if killer is not None and hasattr(server, "npc_death_hooks"):
                area = getattr(npc, "private_area", None)
                tile = (area.spec.loot_tile(npc, killer) if area and area.spec.loot_tile
                        else (npc.cur_x, npc.cur_z))
                context = NpcDeathKillContext(killer, npc, defs, tile)
                server.npc_death_hooks.on_kill(context)
        except Exception:
            logger.exception("NPC kill hook failed for %s", npc.index)
        if server.npc_world.get(npc.index) is not npc:
            continue
        manager = getattr(server, "instance_manager", None)
        instance = manager.session_for_id(manager.npcs.instance_id(npc)) if manager else None
        server.npc_world.despawn(npc, defs.respawn_ticks)
        try:
            if instance is not None:
                manager.handle_boss_kill(instance, npc, server.tick)
            if server.bus is not None:
                server.bus.publish_unbound("npc_death", npc=npc, killer_session=killer)
        except Exception:
            logger.exception("NPC death event failed for %s", npc.index)
        finally:
            if instance is not None and not instance.spec.respawn_npcs:
                manager.npcs.remove(instance, npc)

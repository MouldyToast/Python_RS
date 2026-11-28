"""
api/instances/instance_hooks.py — lifecycle hook wiring (Wave 4,
Layer 6).

Port of OpenRune's InstancesModule DI bindings + the individual hook
classes, mapped onto rsprox-py's existing event surface:

  InstanceBossDeathHook       → "npc_death" unbound bus event (already
                                published by combat_pvn.process_deaths
                                when a kill finalizes) →
                                manager.handle_boss_kill.
  InstanceNpcDamageContributor→ direct call from combat_pvn._land_hit
                                (the single damage-application point
                                for melee/ranged/magic) →
                                manager.record_damage.  See the Wave 4
                                patch — a bus event per hit would be
                                pure overhead.
  InstanceLifecycleScript     → direct call in PlayerLogoutProcess
                                BEFORE saving_service.save() — the
                                "session_logout" bus event fires after
                                the save, too late for the exit-coord
                                persistence handle_logout performs.
  InstanceDeathCleanupHook    → intentionally NOT wired.  Player death
                                telejumps to Lumbridge; tick_reclaim's
                                occupant reconciliation removes them
                                within one tick — identical outcome to
                                OpenRune's removeOccupant-on-death,
                                zero extra coupling to the death code.
  InstanceTickScript          → wired in Wave 3 (GameCycle →
                                tick_reclaim).

register_hooks() is called by GameServer.__init__ right after
init_instance_manager (Wave 4 patch, Edit 3).
"""
import logging

logger = logging.getLogger("rsprox.instances.hooks")


def register_hooks(manager, server):
    bus = getattr(server, "bus", None)
    if bus is None:
        logger.warning("register_hooks: no event bus — boss death hook inactive")
        return

    def _on_npc_death(npc=None, killer_session=None, **_):
        if npc is None:
            return
        # Respawn policy (per settings row): combat has already queued
        # this NPC for respawn (combat_pvn → despawn(respawn_ticks)).
        # For wave-content instances that must NOT happen — the same
        # object would return at full HP 100 ticks later, stalling
        # wave-complete checks. npc_despawner is NpcWorld.delete,
        # which purges the respawn-queue entry.
        inst_id = manager.instance_for_npc(npc)
        if inst_id is not None:
            session = manager.sessions.get(inst_id)
            if (session is not None
                    and not session.spec.respawn_npcs
                    and manager.npc_despawner is not None):
                manager.npc_despawner(npc)
        manager.handle_boss_kill(npc, getattr(server, "tick", 0))

    bus.subscribe_unbound("npc_death", _on_npc_death)
    logger.info("instance lifecycle hooks registered (npc_death)")

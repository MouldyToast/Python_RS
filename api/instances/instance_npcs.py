from api.instances import instance_kill_timer
from api.instances.instance_session import GRACE


class InstanceNpcs:
    def __init__(self, world, sessions, tick):
        self._world = world
        self._sessions = sessions
        self._tick = tick
        self._members = {}
        self._owners = {}
        self._room_groups = {}

    def instance_id(self, npc):
        owner = self._owners.get(npc.index)
        if owner is not None and owner[0] is npc:
            return owner[1]
        return None

    def members(self, instance_id, *, lives=None):
        members = self._members.get(instance_id, {}).values()
        if lives is None:
            return tuple(members)
        return tuple(npc for npc in members if npc.life_id in lives)

    def find(self, instance_id, life_id):
        return next((npc for npc in self._members.get(instance_id, {}).values()
                     if npc.life_id == life_id), None)

    def is_live(self, session, npc):
        """Membership alone survives despawn for death events and natural respawn."""
        return (npc is not None and not npc.dead
                and self._sessions.get(session.id) is session
                and self.instance_id(npc) == session.id
                and self._world.get(npc.index) is npc)

    def live_group(self, session, actors):
        return all(self.is_live(session, npc) for npc in actors)

    def _can_spawn(self, session):
        return self._sessions.get(session.id) is session and session.state != GRACE

    def ensure_group(self, session, spawns, *, replace=False, ready=None):
        if not self._can_spawn(session):
            return None
        key = tuple(spawns)
        groups = self._room_groups.get(session.id, {})
        previous = tuple(self.find(session.id, life) for life in groups.get(key, ()))
        if previous and not replace and self.live_group(session, previous):
            return previous
        for npc in previous:
            if npc is not None:
                self.remove(session, npc)
        groups.pop(key, None)
        actors = self.spawn_group(session, key, movement_locked=True)
        if actors is None:
            return None
        self._room_groups.setdefault(session.id, {})[key] = tuple(npc.life_id for npc in actors)
        if ready is not None:
            ready(actors)
        return actors

    def spawn_configured(self, session, tick, *, replace=False):
        previous = self.members(session.id) if replace else ()
        if self.spawn_group(session, session.spec.npc_spawns, tick=tick) is None:
            return False
        for npc in previous:
            self.remove(session, npc)
        return True

    def spawn_group(self, session, spawns, *, tick=None, movement_locked=False):
        created = []
        previous_timer = session.boss_fight_start_tick
        complete = False
        try:
            for type_id, x, z in spawns:
                npc = self.spawn(session, type_id, x, z, tick=tick, movement_locked=movement_locked)
                if npc is None:
                    return None
                created.append(npc)
            complete = True
            return tuple(created)
        finally:
            if not complete:
                for npc in created:
                    self.remove(session, npc)
                session.boss_fight_start_tick = previous_timer

    def spawn(self, session, type_id, static_x, static_z, *, tick=None, movement_locked=False):
        x, z = session.region.to_instance(static_x, static_z) if session.region else (static_x, static_z)
        return self.spawn_at(session, type_id, x, z, tick=tick, movement_locked=movement_locked)

    def spawn_at(self, session, type_id, x, z, *, tick=None, movement_locked=False):
        if not self._can_spawn(session):
            return None
        npc = self._world.spawn(type_id, x, z, session.spec.src_level, stationary=True,
                                private_area=session if session.region is None else None)
        if npc is None:
            return None
        npc.movement_locked = movement_locked
        self._members.setdefault(session.id, {})[npc.index] = npc
        self._owners[npc.index] = (npc, session.id)
        instance_kill_timer.start(session, npc, self._tick() if tick is None else tick)
        return npc

    def remove(self, session, npc):
        if self.instance_id(npc) != session.id:
            return
        del self._owners[npc.index]
        members = self._members[session.id]
        del members[npc.index]
        if not members:
            del self._members[session.id]
        try:
            self._world.delete(npc)
        except Exception:
            # Keep a failed deletion retryable without reclaiming a slot
            # already reused by an encounter close handler.
            if npc.index not in self._owners:
                self._members.setdefault(session.id, {})[npc.index] = npc
                self._owners[npc.index] = (npc, session.id)
            raise

    def clear(self, session):
        self._room_groups.pop(session.id, None)
        for npc in self.members(session.id):
            self.remove(session, npc)

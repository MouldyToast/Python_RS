from api.instances.instance_session import GRACE


class InstanceNpcs:
    def __init__(self, world, sessions, tick, start_timer):
        self._world = world
        self._sessions = sessions
        self._tick = tick
        self._start_timer = start_timer
        self._members = {}
        self._owners = {}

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

    def live_group(self, session, actors):
        return all(not npc.dead and self.instance_id(npc) == session.id
                   and self._world.get(npc.index) is npc for npc in actors)

    def spawn_configured(self, session, tick, *, replace=False):
        previous = self.members(session.id) if replace else ()
        if self.spawn_group(session, session.spec.npc_spawns, tick=tick) is None:
            return False
        for npc in previous:
            self.remove(session, npc)
        return True

    def spawn_group(self, session, spawns, *, tick=None):
        created = []
        previous_timer = session.boss_fight_start_tick
        for type_id, x, z in spawns:
            npc = self.spawn(session, type_id, x, z, tick=tick)
            if npc is None:
                for spawned in created:
                    self.remove(session, spawned)
                session.boss_fight_start_tick = previous_timer
                return None
            created.append(npc)
        return tuple(created)

    def spawn(self, session, type_id, static_x, static_z, *, tick=None):
        x, z = session.region.to_instance(static_x, static_z)
        return self.spawn_at(session, type_id, x, z, tick=tick)

    def spawn_at(self, session, type_id, x, z, *, tick=None):
        if self._sessions.get(session.id) is not session or session.state == GRACE:
            return None
        npc = self._world.spawn(type_id, x, z, session.spec.src_level, stationary=True)
        if npc is None:
            return None
        self._members.setdefault(session.id, {})[npc.index] = npc
        self._owners[npc.index] = (npc, session.id)
        self._start_timer(session, npc, self._tick() if tick is None else tick)
        return npc

    def remove(self, session, npc):
        if self.instance_id(npc) != session.id:
            return
        del self._owners[npc.index]
        members = self._members[session.id]
        del members[npc.index]
        if not members:
            del self._members[session.id]
        self._world.delete(npc)

    def clear(self, session):
        for npc in self.members(session.id):
            self.remove(session, npc)

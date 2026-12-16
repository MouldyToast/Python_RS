
"""Solo Vorkath instance and encounter lifecycle."""

import random

from api.account.character.persistence_registry import PersistenceSegment
from api.instances.instance_manager import InstanceManager
from engine.game.map_clock import MapClock
from api.account.character.persistence_registry import PersistenceRegistry
from engine.game.ground_obj import GroundObjRegistry
from api.instances.boss_instance_registry import BossInstanceRegistry
from api.instances.instance_script import InstanceScript
from api.instances.instance_settings import InstanceSettings
from .mechanics import ZOMBIFIED_SPAWN
from engine.game.entity.util.pathing_entity_common import exact_move
from engine.game.entity.pathing_entity import delay
from engine.game.player_queue import queue_action


RISING_VORKATH = 8058
SLEEPING_VORKATH = 8059
AWAKE_VORKATH = 8061
ICE_CHUNKS = 31990
INSIDE_TILE = (2272, 4054)
OUTSIDE_TILE = (2272, 4052, 0)
CLIMB_ANIM = 839
CLIMB_TICKS = 2
NORTH = 1024
SOUTH = 0
SPAWN_TILE = (2269, 4062)
POKE_ANIM = 827
WAKE_ANIM = 7950
VORKATH_HEAD = 21907

class VorkathKillCount(PersistenceSegment):
    key = "vorkath_kills"

    def save(self, session):
        return getattr(session, "vorkath_kills", None)

    def load(self, session, data):
        if isinstance(data, int) and data >= 0:
            session.vorkath_kills = data


class VorkathInstanceScript(InstanceScript):
    key = "vorkath"

    def __init__(self, manager: InstanceManager, registry: BossInstanceRegistry, persistence: PersistenceRegistry,
                 ground_objs: GroundObjRegistry, world_clock: MapClock):
        super().__init__(manager, registry, world_clock)
        self.persistence = persistence
        self.ground_objs = ground_objs

    @staticmethod
    def build_spec():
        return InstanceSettings(
            key="vorkath",
            region_ids=[9023],
            enter_coord=INSIDE_TILE,
            exit_coord=OUTSIDE_TILE,
            destroy_when_empty=True,
            boss_npcs=[AWAKE_VORKATH],
            boss_name="Vorkath",
            description="A solo encounter with Vorkath.",
            enter_objects=(ICE_CHUNKS,),
            npc_spawns=[(SLEEPING_VORKATH, *SPAWN_TILE)],
        )

    def configure(self, bus):
        self.persistence.register(VorkathKillCount())
        bus.subscribe_if_absent("npc_op1", SLEEPING_VORKATH, self._poke)
        bus.subscribe_unbound("npc_death", self._on_death)
        bus.subscribe_unbound("instance_ended", self._on_ended)

    def on_enter_object(self, player):
        if player.is_delayed:
            return
        manager = self.manager
        instance = manager.session_for_player(player)
        if instance is not None:
            if instance.key == self.key:
                landing = instance.placement.to_instance(instance.region, *OUTSIDE_TILE[:2])
                self._climb(
                    player, landing, SOUTH,
                    lambda: self._finish_exit(player, instance),
                )
            else:
                manager._mes(player, "You are already inside an instance.")
            return

        result = manager.create(player, self.key, self.registry.get(self.key), self.world_clock.cycle)
        if result[0] == "failed":
            self.complete_instance_entry(player, result)
            return
        instance = result[1]
        # Play the climb in the current map. Rebuild the scene for the
        # instance only after the client has reached the far side.
        self._climb(
            player, INSIDE_TILE, NORTH,
            lambda: self._finish_entry(player, instance, result),
        )

    @staticmethod
    def _climb(player, landing, direction, finish):
        player.player_info_state.set_sequence(CLIMB_ANIM)
        exact_move(player, player.cur_x, player.cur_z, *landing,
                   15, 45, direction)
        delay(player, CLIMB_TICKS)
        queue_action(player, CLIMB_TICKS, lambda _: finish())

    def _finish_entry(self, player, instance, result):
        manager = self.manager
        if manager.session_for_id(instance.id) is not instance:
            return
        if (player.hp <= 0
                or (player.cur_x, player.cur_z, player.cur_level)
                != (*INSIDE_TILE, OUTSIDE_TILE[2])
                or manager.session_for_player(player) is not None):
            manager.cancel_pending_entry(player)
            return
        self.complete_instance_entry(player, result)

    def _finish_exit(self, player, instance):
        if (player.hp > 0
                and self.manager.session_for_player(player) is instance):
            self.default_leave_flow(player)

    def _poke(self, session, npc=None, **_):
        manager = self.manager
        instance = manager.session_for_player(session)
        if (npc is None or instance is None or instance.key != self.key
                or instance.owner != manager._pid(session)
                or manager.instance_for_npc(npc) != instance.id
                or npc.type_id != SLEEPING_VORKATH):
            return

        rising = manager.spawn_in_instance(
            instance, RISING_VORKATH, *SPAWN_TILE)
        if rising is None:
            manager._mes(session, "Vorkath could not wake up. Try poking him again.")
            return

        manager.remove_instance_npc(instance, npc)
        session.player_info_state.set_face_entity(-1)
        session.player_info_state.set_face_square(
            rising.cur_x, rising.cur_z, rising.size, rising.size,
        )
        session.player_info_state.set_sequence(POKE_ANIM, 0)
        rising.anim_id = WAKE_ANIM
        manager.schedule(6, lambda: self._wake(session, instance, rising))

    def _wake(self, player, instance, rising):
        manager = self.manager
        if (manager.session_for_player(player) is not instance
                or manager.instance_for_npc(rising) != instance.id):
            return
        awake = manager.spawn_in_instance(instance, AWAKE_VORKATH, *SPAWN_TILE)
        manager.remove_instance_npc(instance, rising)
        if awake is None:
            manager.spawn_in_instance(instance, SLEEPING_VORKATH, *SPAWN_TILE)
            return
        awake.movement_locked = True
        if manager.npc_force_aggro is not None:
            manager.npc_force_aggro(player, awake)

    def _on_death(self, npc=None, killer_session=None, **_):
        if npc is None or npc.type_id not in (AWAKE_VORKATH, ZOMBIFIED_SPAWN):
            return
        manager = self.manager
        instance = manager.session_for_id(manager.instance_for_npc(npc))
        if instance is None or instance.key != self.key:
            return

        # Let the shared death hook finish kill timing before detaching
        # the defeated NPC and restoring the sleeping form.
        if npc.type_id == ZOMBIFIED_SPAWN:
            manager.schedule(1, lambda: manager.remove_instance_npc(instance, npc))
            return
        manager.schedule(1, lambda: self._reset_after_kill(instance, npc))
        if (killer_session is not None
                and manager.session_for_player(killer_session) is instance):
            self._award_head(killer_session, npc)

    def _award_head(self, player, npc):
        player.vorkath_kills = getattr(player, "vorkath_kills", 0) + 1
        if player.vorkath_kills == 35 or random.randrange(35) == 0:
            self.ground_objs.spawn_and_send(
                player, VORKATH_HEAD, 1, npc.cur_x, npc.cur_z,
                level=npc.level, receiver=player.username.lower(),
                despawn_ticks=200, tick=self.world_clock.cycle)

    def _reset_after_kill(self, instance, npc):
        manager = self.manager
        if manager.instance_for_npc(npc) != instance.id:
            return
        manager.remove_instance_npc(instance, npc)
        instance.damage_contributions.clear()
        if instance.state == "active" and instance.occupants:
            manager.spawn_in_instance(instance, SLEEPING_VORKATH, *SPAWN_TILE)

    def _on_ended(self, instance_id=None, key=None, **_):
        if key != self.key:
            return
        region = self.manager.regions.get(instance_id)
        if region is None:
            return
        x, z = region.base_x, region.base_z
        east = region.north_east.x
        north = region.north_east.z
        self.manager.loc_world.clear_rect(x, z, east, north)
        self.ground_objs.clear_area(x, z, east - 1, north - 1)




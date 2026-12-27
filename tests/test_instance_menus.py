from engine.world import current_world
from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from weakref import ref

from api.combat.combat_commons.types import CombatState
from api.instances import instance_manager, instance_settings
from api.instances.instance_manager import InstanceManager
from api.instances.instance_region import InstanceRegion
from api.player_output.interfaces import InterfaceState
from api.instances.instance_script import InstanceScript
from engine.events.event_bus import EventBus
from engine.game.npc_world import NpcWorld
from engine.game.movement import telejump
from engine.game.player_queue import is_delayed, process_queues
from net.player_session import PlayerSession
from net.player_info import PlayerInfoState


class CopiedEncounter(InstanceScript):
    key = "fixture"


class InstanceLifecycle(TestCase):
    def setUp(self):
        self.bus = EventBus()
        self.server = SimpleNamespace(npc_world=NpcWorld(), bus=self.bus, tick=100, _players={})
        self.regions = Mock()
        self.regions.allocate.return_value = InstanceRegion(1, 0, 6400, 6400, 2240, 4672, 0, 64, 64)
        self.jump = Mock()
        self.manager = InstanceManager(self.regions, self.server, do_telejump=self.jump)
        self.server.instance_manager = self.manager
        self.enterContext(patch.object(current_world(), "instance_manager", self.manager))
        self.addCleanup(instance_settings.SETTINGS.pop, "fixture")
        instance_settings.register_settings(instance_settings.InstanceSettings(
            "fixture", [9033], enter_coord=(2271, 4680), exit_coord=(3067, 10254, 0),
            boss_npcs=[3127], max_players=5,
        ))
        self.script = CopiedEncounter()
        self.script.startup(self.bus, self.server)
        player = self.player = PlayerSession("Owner", 1, None, None, None, Mock(), fully_ready=True,
                                             packet_writer=Mock(), player_info_state=PlayerInfoState(1))
        player.cur_x = player.build_center_x = 3067
        player.cur_z = player.build_center_z = 10253
        player.cur_level = 0
        player.ui = InterfaceState(self.bus)
        player.combat = CombatState()
        player.varps = Mock(flush_changed=lambda: ())

    def create(self, owner):
        result, session, _ = self.manager.create(owner, "fixture", 100)
        self.assertEqual(result, "created")
        self.manager.npcs.spawn(session, 3127, 2271, 4694, tick=100)
        return session

    def friend(self):
        return self.create(SimpleNamespace(username="Friend"))

    def test_failed_map_read_releases_owner(self):
        self.regions.allocate.side_effect = OSError("map")
        with self.assertLogs("rsprox.instances.manager", level="WARNING"):
            self.assertEqual(self.manager.create(self.player, "fixture", 100)[0], "failed")
        self.assertFalse(self.manager.sessions)

    def finish_death(self, npc):
        from api.combat.death.npc_death import process_deaths

        npc.dead = True
        npc.hp = 0
        defs = {npc.type_id: SimpleNamespace(respawn_ticks=2)}
        process_deaths(self.server, defs, (), [npc])

    def test_room_callback_released_only_after_successful_swap(self):
        session = self.create(self.player)
        room = instance_settings.InstanceRoom((9033,), (2256, 4690, 0))
        old = session.region
        events = []

        def callback():
            events.append("old")

        retained = ref(callback)
        self.manager.schedule_in_region(session, 50, callback)
        del callback
        self.manager.schedule(2, lambda: events.append("session"), session=session)
        self.regions.allocate.side_effect = OSError("unavailable")
        with self.assertLogs("rsprox.instances.manager", level="WARNING"):
            self.assertFalse(self.manager.swap_region(session, room))
        self.assertIsNotNone(retained())
        self.regions.allocate.side_effect = None
        self.regions.allocate.return_value = replace(old, uid=2, slot=1, base_x=6600)
        self.assertTrue(self.manager.swap_region(session, room))
        self.assertIsNone(retained())
        self.manager.schedule(1, lambda: events.append("stale"), session=session, region=old)
        self.manager.schedule_in_region(session, 2, lambda: events.append("new"))
        self.manager.tick_reclaim(102)
        self.assertEqual(events, ["session", "new"])
        self.assertFalse(self.manager._scheduled)

    def test_destroy_during_dispatch_cancels_due_and_future_owned_work(self):
        session = self.create(self.player)
        self.regions.allocate.return_value = replace(session.region, uid=2, slot=1, base_x=6600)
        other = self.friend()
        events = []

        def end():
            self.manager.destroy(session)
            self.manager.schedule_in_region(session, 1, lambda: events.append("late"))
            self.manager.schedule(0, lambda: events.append("next"))

        self.manager.schedule_in_region(session, 1, end)
        self.manager.schedule_in_region(session, 1, lambda: events.append("room"))
        self.manager.schedule(1, lambda: events.append("session"), session=session)
        self.manager.schedule(50, lambda: events.append("later"), session=session)
        self.manager.schedule_in_region(session, 50, lambda: events.append("retry"))
        self.manager.schedule(1, lambda: events.append("cleanup"))
        self.manager.schedule_in_region(other, 2, lambda: events.append("other"))
        self.manager.tick_reclaim(101)
        self.assertEqual(events, ["cleanup"])
        self.manager.tick_reclaim(102)
        self.assertEqual(events, ["cleanup", "other", "next"])
        self.assertFalse(self.manager._scheduled)

    def test_swap_during_dispatch_skips_due_old_room_and_isolates_callback_failure(self):
        session = self.create(self.player)
        self.regions.allocate.return_value = replace(session.region, uid=2, slot=1, base_x=6600)
        room = instance_settings.InstanceRoom((9033,), (2256, 4690, 0))
        events = []
        self.manager.schedule_in_region(session, 1, lambda: self.manager.swap_region(session, room))
        self.manager.schedule_in_region(session, 1, lambda: events.append("stale"))
        self.manager.schedule(1, Mock(side_effect=RuntimeError("failed")), session=session)
        self.manager.schedule(1, lambda: events.append("survived"), session=session)
        with self.assertLogs("rsprox.instances.manager", level="ERROR") as logs:
            self.manager.tick_reclaim(101)
        self.assertEqual(len(logs.records), 1)
        self.assertEqual(events, ["survived"])
        self.assertFalse(self.manager._scheduled)

    def test_failed_reconciliation_skips_timer_until_next_tick(self):
        session = self.create(self.player)
        self.server._players[1] = self.player
        self.player.cur_x, self.player.cur_z = session.region.base_x, session.region.base_z
        self.manager.finalize_entry(self.player, session)
        session.spec.time_limit_ticks = 500
        ticks = Mock()
        self.bus.subscribe_unbound("instance_time_tick", ticks)
        other = self.create(SimpleNamespace(username="other"))
        other.add_occupant(SimpleNamespace(username="missing"))
        with patch.object(session.region, "contains", side_effect=ValueError("bounds")):
            with self.assertLogs("rsprox.instances.manager", level="ERROR"):
                self.manager.tick_reclaim(101)
        self.assertFalse(other.occupants)
        ticks.assert_not_called()
        self.assertIs(self.manager.session_for_player(self.player), session)
        self.manager.tick_reclaim(102)
        self.assertEqual(ticks.call_args.kwargs["elapsed_ticks"], 2)

    def test_timer_failure_does_not_block_grace_expiry_or_process_retired_room(self):
        session = self.create(self.player)
        self.server._players[1] = self.player
        self.player.cur_x, self.player.cur_z = session.region.base_x, session.region.base_z
        self.manager.finalize_entry(self.player, session)
        session.spec.time_limit_ticks = 500
        retired = self.create(SimpleNamespace(username="retired"))
        other = self.create(SimpleNamespace(username="other"))
        for room in (retired, other):
            room.spec.grace_ticks = 1
            room.enter_grace(100)

        def fail(**kwargs):
            self.manager.destroy(retired)
            raise RuntimeError("timer")

        self.bus.subscribe_unbound("instance_time_tick", fail)
        with self.assertLogs("rsprox.instances.manager", level="ERROR"):
            self.manager.tick_reclaim(101)
        self.assertIsNone(self.manager.session_for_id(retired.id))
        self.assertEqual(retired.state, instance_manager.GRACE)
        self.assertTrue(other.destroyed)
        self.assertFalse(self.manager.npcs.members(other.id))

    def test_grace_exit_retries_only_if_player_is_still_inside(self):
        session = self.create(self.player)
        self.server._players[1] = self.player
        self.player.cur_x, self.player.cur_z = session.region.base_x, session.region.base_z
        self.manager.finalize_entry(self.player, session)
        session.spec.grace_ticks = 1
        session.enter_grace(100)
        leave = Mock()
        self.bus.subscribe_unbound("instance_player_leave", leave)

        def move_then_fail(player, x, z, level):
            telejump(player, x, z, level)
            raise RuntimeError("after movement")

        for tick, failure in ((101, RuntimeError("before movement")), (102, move_then_fail)):
            self.jump.side_effect = failure
            with self.assertLogs("rsprox.instances.manager", level="ERROR") as logs:
                self.manager.tick_reclaim(tick)
            self.assertIn("movement", logs.output[0])
            self.assertIs(self.manager.session_for_player(self.player), session)
            leave.assert_not_called()
            self.regions.free.assert_not_called()
        self.manager.tick_reclaim(103)
        self.assertEqual(self.jump.call_count, 2)
        leave.assert_called_once()
        self.regions.free.assert_called_once_with(session.region)
        self.assertIsNone(self.manager.session_for_player(self.player))

    def test_failed_region_release_retires_owner_and_continues_reclaim(self):
        first = self.create(self.player)
        self.regions.allocate.return_value = replace(first.region, uid=2, slot=1, base_x=6600)
        second = self.manager._allocate_session("other", first.spec)
        for room in (first, second):
            room.spec.reclaim_ticks = 1
            room.add_occupant(SimpleNamespace(username=room.owner))
            room.remove_occupant(room.owner, 100)
        self.regions.free.side_effect = [OSError("region release"), None]
        with self.assertLogs("rsprox.instances.manager", level="ERROR") as logs:
            self.manager.tick_reclaim(101)
        self.assertIn("region release", logs.output[0])
        self.assertEqual(self.regions.free.call_count, 2)
        self.assertFalse(self.manager.owner_index)
        self.assertFalse(self.manager.sessions)
        self.assertFalse(self.manager.npcs.members(first.id))

    def test_destroy_survives_failed_encounter_close(self):
        from api.bosses.runtime.encounter_registry import EncounterRegistry
        from api.bosses.runtime.instance_encounter import InstanceEncounter

        registry = EncounterRegistry()
        self.enterContext(patch.object(current_world(), "encounters", registry))
        instance = self.create(self.player)
        world, npcs = self.server.npc_world, self.manager.npcs
        boss, = npcs.members(instance.id)
        other = npcs.spawn_at(instance, 3127, 6401, 6401)
        encounter = registry.of(boss, SimpleNamespace(spec=SimpleNamespace(phases={})))
        close = Mock(side_effect=RuntimeError("broken teardown"))
        encounter.instance_run = InstanceEncounter(
            self.manager, self.server, instance, self.player, encounter, None, None, close)
        with self.assertLogs("rsprox", level="ERROR") as logs:
            self.manager.destroy(instance)
        self.assertIn("broken teardown", logs.output[0])
        close.assert_called_once_with()
        self.assertIsNone(registry.current(boss))
        self.assertFalse(npcs.members(instance.id))
        for npc in (boss, other):
            self.assertIsNone(npcs.instance_id(npc))
            self.assertIsNone(npc._world)
        self.assertFalse(world.npcs or world._zone_index or world._region_index)
        self.assertFalse(world._active_npcs or world._pending_npcs or world._changed_npcs)
        self.assertFalse(world._respawn_queue)
        self.regions.free.assert_called_once_with(instance.region)
        self.assertIsNone(self.manager.session_for_player(self.player))

    def test_arena_and_grace_warn_independently_once_per_threshold(self):
        self.server._players[1] = self.player
        session = self.create(self.player)
        self.manager.finalize_entry(self.player, session)
        session.spec.time_limit_ticks = session.spec.grace_ticks = 200
        self.manager._mes = mes = Mock()
        for tick in (199, 200, 201, 250, 251):
            self.manager._tick_active_timer(session, tick)
        self.assertEqual([row.args[1] for row in mes.call_args_list], [
            "Your instance will end in 1 minute.", "Your instance will end in 30 seconds."])
        session.enter_grace(300)
        mes.reset_mock()
        for tick in (450, 451):
            self.manager._tick_grace_timer(session, tick)
        self.assertEqual([row.args[1] for row in mes.call_args_list], [
            "You will be removed from the instance in 1 minute.",
            "You will be removed from the instance in 30 seconds."])

    def test_failed_allocation_and_stale_removal_leave_live_slot_untouched(self):
        from copy import copy

        instance = self.create(self.player)
        world, npcs = self.server.npc_world, self.manager.npcs
        boss, = npcs.members(instance.id)
        stale = copy(boss)
        self.assertIsNone(npcs.instance_id(stale))
        npcs.remove(instance, stale)
        world.despawn(stale, 1)
        self.assertFalse(world._respawn_queue)
        world.delete(stale)
        self.enterContext(patch("engine.game.npc_world.MAX_NPC_INDEX", len(world.npcs)))
        with self.assertLogs("rsprox.npcworld", level="WARNING"):
            self.assertIsNone(npcs.spawn(instance, 3127, 2271, 4694))
        self.assertEqual(npcs.members(instance.id), (boss,))
        self.assertEqual(world.npcs_in_range(boss.cur_x, boss.cur_z, 0), [boss])
        npcs.remove(instance, boss)
        npcs.remove(instance, boss)
        self.assertFalse(npcs.members(instance.id))
        self.assertFalse(world.npcs_in_range(boss.cur_x, boss.cur_z, 0))

    def test_jad_split_sees_owner_and_failed_listener_cannot_leak_parent(self):
        from content.bosses.jad.instance import JadInstanceScript, TZ_KEK, TZ_KEK_SPAWN

        JadInstanceScript().startup(self.bus, self.server)
        result, instance, _ = self.manager.create(self.player, "jad", 100)
        self.assertEqual(result, "created")
        npcs = self.manager.npcs
        parent = npcs.spawn_at(instance, TZ_KEK[0], 6411, 6412)
        self.bus.subscribe_unbound("npc_death", Mock(side_effect=RuntimeError("listener")))
        with self.assertLogs("rsprox.combat", level="ERROR"):
            self.finish_death(parent)
        self.assertIsNone(npcs.instance_id(parent))
        self.assertEqual([(n.type_id, n.cur_x, n.cur_z) for n in npcs.members(instance.id)],
                         [(TZ_KEK_SPAWN, 6411, 6412), (TZ_KEK_SPAWN, 6412, 6412)])
        self.assertFalse(self.server.npc_world._respawn_queue)
        self.manager.destroy(instance)
        self.assertFalse(self.server.npc_world.npcs)

    def test_vorkath_same_slot_wake_and_immediate_death_reset(self):
        from content.bosses.vorkath.instance import SLEEPING_VORKATH, RISING_VORKATH, AWAKE_VORKATH

        self.server._players[1] = self.player
        self.server.combat_system = Mock()
        self.climb_ice()
        process_queues(self.player)
        instance = self.manager.session_for_player(self.player)
        npcs = self.manager.npcs
        sleeping, = npcs.members(instance.id)
        self.bus.publish("npc_op1", SLEEPING_VORKATH, session=self.player, npc=sleeping)
        self.assertEqual(sleeping.type_id, RISING_VORKATH)
        self.assertIsNone(sleeping.anim_id)
        self.server.tick = 101
        self.manager.tick_reclaim(101)
        self.assertEqual(sleeping.anim_id, 7950)
        self.manager.tick_reclaim(107)
        rising, = npcs.members(instance.id)
        self.assertEqual(rising.type_id, RISING_VORKATH)
        self.server.tick = 108
        self.manager.tick_reclaim(108)
        awake, = npcs.members(instance.id)
        self.assertEqual(awake.type_id, AWAKE_VORKATH)
        self.assertIs(awake, sleeping)
        self.server.combat_system.engage_npc.assert_not_called()
        self.server.tick = 114
        self.manager.tick_reclaim(114)
        self.server.combat_system.engage_npc.assert_called_once_with(awake, self.player)
        self.assertEqual(instance.boss_fight_start_tick, 108)
        self.manager.record_damage(awake, self.player, 10)
        self.finish_death(awake)
        self.assertTrue(instance.damage_contributions.is_empty)
        self.assertFalse(npcs.members(instance.id))
        self.manager.sync_area(self.player)
        reset, = npcs.members(instance.id)
        self.assertEqual(reset.type_id, SLEEPING_VORKATH)

    def test_vorkath_wake_cannot_replace_a_new_rising_life(self):
        from content.bosses.vorkath.instance import SLEEPING_VORKATH

        self.server._players[1] = self.player
        self.server.combat_system = Mock()
        self.climb_ice()
        process_queues(self.player)
        instance = self.manager.session_for_player(self.player)
        sleeping, = self.manager.npcs.members(instance.id)
        self.bus.publish("npc_op1", SLEEPING_VORKATH, session=self.player, npc=sleeping)
        rising, = self.manager.npcs.members(instance.id)
        world = self.server.npc_world
        world.despawn(rising, 1)
        world.process_world_main(101)
        world.process_tick()
        self.manager.tick_reclaim(106)
        self.assertIs(world.get(rising.index), rising)
        self.server.combat_system.engage_npc.assert_not_called()

    def test_vorkath_acid_cleanup_preserves_a_new_pool_on_the_same_tile(self):
        from content.bosses.vorkath import mechanics
        from engine.game.loc_world import LocWorld
        from engine.routefinder.collision_map import CollisionFlagMap

        self.addCleanup(current_world().zone_updates.clear_pending)
        self.server._players[1] = self.player
        self.climb_ice()
        process_queues(self.player)
        instance = self.manager.session_for_player(self.player)
        boss, = self.manager.npcs.members(instance.id)
        self.player.hp = 50
        effect = SimpleNamespace(session=self.player, npc=boss, tick=100, encounter=Mock())
        special = mechanics.VorkathSpecial(effect, self.manager, instance)
        world = instance.loc_world
        x, z = self.player.cur_x + 2, self.player.cur_z
        with patch.object(special, "acid_tiles", return_value=[(x, z)]), patch.object(
                mechanics, "_ground_projectile"):
            special.acid_barrage()
            self.server.tick = 103
            self.manager.tick_reclaim(103)
        self.assertEqual(world.live_loc_is(x, z, 0, 32000)[0], 10)
        current = world.place_loc(x, z, 0, 32000, 10, 0, duration=8)
        self.manager.npcs.remove(instance, boss)
        self.manager.tick_reclaim(104)
        self.assertEqual(effect.encounter.damage_scale, 1.0)
        self.assertEqual(world.remaining_ticks(x, z, 0, 10), 8)
        self.assertTrue(current.remove())

    def test_vorkath_bomb_cannot_hit_from_a_respawned_boss(self):
        from content.bosses.vorkath import mechanics

        self.server._players[1] = self.player
        self.climb_ice()
        process_queues(self.player)
        instance = self.manager.session_for_player(self.player)
        boss, = self.manager.npcs.members(instance.id)
        self.player.hp = 50
        effect = SimpleNamespace(session=self.player, npc=boss, tick=100, encounter=Mock())
        with patch.object(mechanics, "_ground_projectile", return_value=2), \
                patch.object(mechanics, "spotanim_map") as impact:
            mechanics.dragonfire_bomb(effect)
            world = self.server.npc_world
            world.despawn(boss, 1)
            world.process_world_main(101)
            world.process_tick()
            self.assertTrue(self.manager.npcs.is_live(instance, boss))
            self.manager.tick_reclaim(102)
            impact.assert_not_called()
        self.assertFalse(self.player.combat.incoming_hits)

    def test_vorkath_spawn_chases_without_automatic_combat(self):
        self._vorkath_spawn_chase(respawn=False)

    def test_vorkath_spawn_chase_cannot_explode_a_new_life(self):
        self._vorkath_spawn_chase(respawn=True)

    def _vorkath_spawn_chase(self, *, respawn):
        from api.combat.npc_targeting import process_aggression, process_retaliates
        from content.bosses.vorkath import mechanics

        player = self.player
        self.server._players[1] = player
        self.server.combat_system = Mock()
        self.climb_ice()
        process_queues(player)
        instance = self.manager.session_for_player(player)
        boss, = self.manager.npcs.members(instance.id)
        player.hp = 50
        player.player_info_state.combat_level = 3
        effect = SimpleNamespace(session=player, npc=boss, tick=100, encounter=Mock())
        special = mechanics.VorkathSpecial(effect, self.manager, instance)
        defs = self.server.combat_system.npc_combat
        defs.get.return_value.hitpoints = 30
        defs.file_cards = {8063: {"aggressive": True}}
        tile = (player.cur_x + 7, player.cur_z)
        with patch.object(special, "spawn_tile", return_value=tile), patch.object(
                mechanics, "send_npc_projectile", return_value=30), patch.object(
                mechanics, "_ground_projectile", return_value=1):
            special.ice_and_spawn()
            for tick in range(101, 106):
                self.server.tick = tick
                self.manager.tick_reclaim(tick)
        add, = [n for n in self.manager.npcs.members(instance.id) if n is not boss]
        add.defn = SimpleNamespace(vislevel=70, size=1)
        self.assertEqual(add.face_index, player.player_index)
        process_aggression(self.server, defs, player, player.combat, 104)
        player.combat.queue_npc_retaliation(add, player.player_index, 104)
        process_retaliates(self.server, defs, player, player.combat, 105)
        self.assertIsNone(add.target_index)
        self.assertEqual(add.action_delay, 0)
        if respawn:
            world = self.server.npc_world
            world.despawn(add, 1)
            world.process_world_main(105)
            world.process_tick()
            world.telejump(add, player.cur_x + 1, player.cur_z)
            self.manager.tick_reclaim(106)
            self.assertTrue(self.manager.npcs.is_live(instance, add))
            self.assertFalse(player.combat.incoming_hits)
            self.assertFalse(effect.encounter.invulnerable)
            return
        add.cur_x = player.cur_x + 1
        self.manager.tick_reclaim(106)
        self.assertFalse(player.combat.incoming_hits)
        self.server.tick = 107
        self.manager.tick_reclaim(107)
        self.assertEqual(player.combat.incoming_hits[-1].damage, 60)
        self.assertIsNone(self.manager.npcs.instance_id(add))
        self.assertFalse(effect.encounter.invulnerable)

    def test_spawn_exception_restores_roster_and_fight_timer(self):
        instance = self.create(self.player)
        npcs = self.manager.npcs
        original, = npcs.members(instance.id)
        world = self.server.npc_world
        spawn = world.spawn

        def fail_second(type_id, *args, **kwargs):
            if type_id == 240:
                raise ValueError("bad spawn")
            return spawn(type_id, *args, **kwargs)

        with patch.object(world, "spawn", fail_second), self.assertRaisesRegex(ValueError, "bad spawn"):
            npcs.spawn_group(instance, [(3127, 2271, 4694), (240, 2272, 4694)], tick=120)
        self.assertEqual(npcs.members(instance.id), (original,))
        self.assertEqual(world.npcs, {original.index: original})
        self.assertEqual(instance.boss_fight_start_tick, 100)

    def test_start_listener_failure_releases_instance(self):
        def abort(**_):
            raise RuntimeError("start cancelled")

        self.bus.subscribe_unbound("instance_started", abort)
        with self.assertRaisesRegex(RuntimeError, "start cancelled"):
            self.manager.create(self.player, "fixture", 100)
        self.assertFalse(self.manager.sessions)
        self.assertFalse(self.manager.owner_index)
        self.regions.free.assert_called_once()

    def pending_friend_entry(self):
        session = self.friend()
        session.spec.max_players = 1
        result = self.manager.join(self.player, session, 100)
        self.assertEqual(result[0], "joined")
        with patch.object(self.script, "enter_transition") as transition:
            self.script.complete_instance_entry(self.player, result)
        return session, transition.call_args.args[1]

    def test_delayed_entry_rechecks_capacity_before_jump(self):
        session, enter = self.pending_friend_entry()
        other = SimpleNamespace(username="Other")
        self.manager.finalize_entry(other, session)
        enter()
        self.jump.assert_not_called()
        self.assertIsNone(self.manager.session_for_player(self.player))
        self.assertEqual(session.occupants, {"other"})

    def test_delayed_entry_rechecks_grace_before_jump(self):
        session, enter = self.pending_friend_entry()
        session.enter_grace(101)
        enter()
        self.jump.assert_not_called()
        self.assertIsNone(self.manager.session_for_player(self.player))
        self.assertFalse(session.occupants)

    def test_listener_that_ends_creation_cannot_publish_dead_room(self):
        def end(instance_id, **_):
            self.manager.destroy(self.manager.session_for_id(instance_id))

        self.bus.subscribe_unbound("instance_started", end)
        result = self.manager.create(self.player, "fixture", 100)
        self.assertEqual(result[0], "failed")
        self.assertFalse(self.manager.sessions)
        self.regions.free.assert_called_once()

    def test_pending_respawn_is_owned_but_cannot_hold_grace_open(self):
        session = self.create(self.player)
        self.manager.finalize_entry(self.player, session)
        boss, = self.manager.npcs.members(session.id)
        boss.hp = 100
        self.server.npc_world.despawn(boss, 5)
        self.assertEqual(self.manager.npcs.instance_id(boss), session.id)
        self.assertFalse(self.manager.npcs.is_live(session, boss))
        session.spec.time_limit_ticks = 1
        self.manager._mes = Mock()
        self.manager._tick_active_timer(session, 101)
        self.assertEqual(session.state, instance_manager.GRACE)
        self.server.npc_world.process_world_main(5)
        self.server.npc_world.process_tick()
        self.assertIsNone(self.server.npc_world.get(boss.index))

    def test_jad_healer_poll_stops_on_respawn(self):
        from content.bosses.jad.instance import FINAL_WAVE, JadInstanceScript, LOC_CAVE_ENTRANCE, YT_HURKOT

        script = JadInstanceScript()
        script.startup(self.bus, self.server)
        self.server._players[1] = self.player
        self.server.combat_system = Mock()
        self.regions.allocate.return_value = InstanceRegion(1, 0, 6400, 6400, 2368, 5056, 0, 64, 64)
        self.jump.side_effect = telejump
        self.bus.publish("loc_op1", LOC_CAVE_ENTRANCE, session=self.player, info={})
        instance = self.manager.session_for_player(self.player)
        script._state[instance.id]["wave"] = FINAL_WAVE - 1

        def tick(now):
            self.server.tick = now
            self.manager.tick_reclaim(now)

        tick(105)
        jad, = self.manager.npcs.members(instance.id)
        jad.max_hp, jad.hp = 250, 100
        tick(106)
        self.assertEqual([n.type_id for n in self.manager.npcs.members(instance.id)[1:]], [YT_HURKOT] * 4)
        jad.hp = jad.max_hp
        tick(107)
        self.assertFalse(script._state[instance.id]["healers_spawned"])
        world = self.server.npc_world
        world.despawn(jad, 1)
        world.process_world_main(world.tick + 1)
        world.process_tick()
        jad.max_hp, jad.hp = 250, 100
        tick(108)
        self.assertEqual(len(self.manager.npcs.members(instance.id)), 5)
        self.assertFalse(self.manager._scheduled)

    def test_jad_rejoin_cancels_previous_wave_start(self):
        from content.bosses.jad.instance import JadInstanceScript

        JadInstanceScript().startup(self.bus, self.server)
        self.regions.allocate.return_value = InstanceRegion(1, 0, 6400, 6400, 2368, 5056, 0, 64, 64)
        self.server._players[1] = self.player
        self.server.combat_system = Mock()
        _, instance, _ = self.manager.create(self.player, "jad", 100)
        self.server.tick = 101
        result, _, tile = self.manager.join(self.player, instance, 101)
        self.assertEqual(result, "joined")
        self.player.cur_x, self.player.cur_z, self.player.cur_level = tile
        self.manager.finalize_entry(self.player, instance)
        self.manager.tick_reclaim(105)
        self.assertFalse(self.manager.npcs.members(instance.id))
        self.manager.tick_reclaim(106)
        self.assertEqual(len(self.manager.npcs.members(instance.id)), 1)

    def test_jad_wave_cannot_start_after_region_swap_in_same_session(self):
        from content.bosses.jad.instance import JadInstanceScript, LOC_CAVE_ENTRANCE

        JadInstanceScript().startup(self.bus, self.server)
        self.server._players[1] = self.player
        self.server.combat_system = Mock()
        self.regions.allocate.return_value = InstanceRegion(1, 0, 6400, 6400, 2368, 5056, 0, 64, 64)
        self.jump.side_effect = telejump
        self.bus.publish("loc_op1", LOC_CAVE_ENTRANCE, session=self.player, info={})
        session = self.manager.session_for_player(self.player)
        self.regions.allocate.return_value = replace(session.region, uid=2, slot=1, base_x=6600)
        room = instance_settings.InstanceRoom((9551,), (2412, 5114, 0))
        self.assertTrue(self.manager.swap_region(session, room))
        self.manager.tick_reclaim(105)
        self.assertIs(self.manager.session_for_player(self.player), session)
        self.assertFalse(self.manager.npcs.members(session.id))
        self.server.combat_system.engage_npc.assert_not_called()

    def climb_ice(self):
        from content.bosses.vorkath.instance import VorkathInstanceScript

        self.server.persistence_registry = Mock()
        from engine.game.loc_world import LocWorld
        from engine.game.ground_obj import GroundObjRegistry
        from engine.routefinder.collision_map import CollisionFlagMap
        self.server.loc_world = LocWorld(CollisionFlagMap(), {})
        self.server.ground_objs = GroundObjRegistry()
        self.player.varps.get_varp.return_value = 215
        self.server._players[1] = self.player
        VorkathInstanceScript().startup(self.bus, self.server)
        self.player.cur_x, self.player.cur_z = 2272, 4052
        self.jump.side_effect = telejump
        self.bus.publish("loc_op1", 31990, session=self.player, info={})
        self.assertTrue(is_delayed(self.player))
        self.assertEqual(self.player.cur_z, 4054)
        self.manager.sync_area(self.player)
        self.regions.allocate.assert_not_called()
        process_queues(self.player)
        self.jump.assert_not_called()

    def test_vorkath_interruption_leaves_no_pending_entry(self):
        self.climb_ice()
        telejump(self.player, 2272, 4052)
        self.manager.sync_area(self.player)
        process_queues(self.player)
        self.assertFalse(self.manager.owner_index)
        self.assertFalse(self.manager.sessions)
        self.jump.assert_not_called()

    def test_vorkath_exit_follows_actual_tile_after_interruption(self):
        self.climb_ice()
        process_queues(self.player)
        player = self.player
        instance = self.manager.session_for_player(player)
        self.assertIsNotNone(instance)
        self.assertEqual((player.cur_x, player.cur_z), (2272, 4054))
        self.bus.publish("loc_op1", 31990, session=player, info={})
        telejump(player, 2272, 4055)
        self.manager.sync_area(player)
        process_queues(player)
        process_queues(player)
        self.assertIs(self.manager.session_for_player(player), instance)
        self.assertEqual(player.cur_z, 4055)
        self.bus.publish("loc_op1", 31990, session=player, info={})
        self.manager.sync_area(player)
        process_queues(player)
        process_queues(player)
        self.assertIsNone(self.manager.session_for_player(player))
        self.assertEqual((player.cur_x, player.cur_z), (2272, 4052))

    def test_reconcile_uses_copied_bounds(self):
        instance = self.create(self.player)
        self.server._players[1] = self.player
        self.manager.finalize_entry(self.player, instance)
        region = instance.region
        region.width_tiles = 128
        self.player.cur_x = region.base_x + 127
        self.player.cur_z = region.base_z
        self.manager.tick_reclaim(101)
        self.assertIs(self.manager.session_for_player(self.player), instance)
        self.player.cur_x = region.base_x - 1
        self.manager.tick_reclaim(102)
        self.assertIsNone(self.manager.session_for_player(self.player))
        self.assertFalse(instance.occupants)

    def test_delayed_entry_cannot_enter_a_recycled_slot(self):
        result = self.manager.create(self.player, "fixture", 100)
        pending = []
        with patch.object(self.script, "enter_transition", lambda player, done: pending.append(done)):
            self.script.complete_instance_entry(self.player, result)
        self.manager.destroy(result[1])
        self.regions.allocate.return_value = replace(result[1].region, uid=2)
        replacement = self.create(self.player)
        pending.pop()()
        self.jump.assert_not_called()
        self.assertFalse(result[1].occupants)
        self.assertFalse(replacement.occupants)
        self.assertNotIn("owner", self.manager.player_index)

    def test_join_elsewhere_preserves_guests_and_stale_leave_preserves_membership(self):
        owned = self.create(self.player)
        self.manager.finalize_entry(self.player, owned)
        guest = SimpleNamespace(username="Guest")
        self.manager.finalize_entry(guest, owned)
        self.manager.leave(self.player, owned, 101)
        self.regions.allocate.return_value = replace(owned.region, uid=2, base_x=6600)
        target = self.friend()
        result = self.manager.join(self.player, target, 102)
        self.assertEqual(result[0], "joined")
        self.script.complete_instance_entry(self.player, result)
        self.assertIs(self.manager.session_for_player(guest), owned)
        self.manager.leave(self.player, owned, 103)
        self.assertIs(self.manager.session_for_player(self.player), target)

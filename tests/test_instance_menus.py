from engine.world import current_world
from collections import deque
from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from weakref import ref

from api.combat.combat_commons.types import CombatState
from api.instances import instance_manager, instance_settings
from api.instances.instance_manager import InstanceManager
from engine.game.ground_obj import GroundObjRegistry
from engine.game.loc_world import LocWorld
from engine.routefinder.collision_map import CollisionFlagMap
from api.player_output import dialogs, ui_api
from api.player_output.interfaces import InterfaceState
from api.instances.instance_script import InstanceScript
from content.bosses.kbd import instance as kbd
from engine.events.event_bus import EventBus
from engine.game.npc_world import NpcWorld
from engine.game.inv import INV_BANK, get_inv, _get_inv
from engine.game.movement import telejump
from engine.game.player_queue import delay, is_delayed, process_queues
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from net.player_session import PlayerSession
from net import client_encoders
from net.player_info import PlayerInfoState
from net.protocol_defs_r243 import ClientProt
from tests.fixtures import entity_definitions


class PrivateEncounter(InstanceScript):
    key = "fixture"

    def on_enter_object(self, player):
        self.default_instance_entry(player)

    def configure(self, bus, server):
        bus.subscribe_if_absent("loc_op5", kbd.LOC_KBD_ENTER, self.default_instance_entry)


class InstanceMenus(TestCase):
    def setUp(self):
        self.bus = EventBus()
        self.server = SimpleNamespace(npc_world=NpcWorld(), bus=self.bus, packet_registry=PacketHandlerRegistry(), tick=100, _players={})
        self.regions = self.server.instance_regions = Mock()
        self.server.loc_world = LocWorld(CollisionFlagMap(), {})
        self.server.ground_objs = GroundObjRegistry()
        self.jump = Mock()
        self.manager = InstanceManager(self.server, do_telejump=self.jump)
        self.server.instance_manager = self.manager
        self.enterContext(patch.object(current_world(), "instance_manager", self.manager))
        spec = replace(instance_settings.get_settings("kbd"), key="fixture",
                       leave_on_teleport=False)
        self.addCleanup(instance_settings.SETTINGS.pop, "fixture")
        instance_settings.register_settings(spec)
        self.script = PrivateEncounter()
        self.script.startup(self.bus, self.server)
        dialogs.register_dialog_packets(self.bus, self.server.packet_registry)
        dispatcher = InteractionDispatcher(entity_definitions(), None)
        dispatcher.bus = self.bus
        self.inputs = PlayerInputProcess(Mock(), dispatcher, self.bus, None, Mock(),
                                         packet_registry=self.server.packet_registry)
        player = self.player = PlayerSession("Owner", 1, None, None, None, Mock(), fully_ready=True,
                                             packet_writer=Mock(), player_info_state=PlayerInfoState(1))
        player.incoming_packets = deque()
        player.cur_x = player.build_center_x = 3067
        player.cur_z = player.build_center_z = 10253
        player.cur_level = 0
        player.ui = InterfaceState(self.bus)
        player.combat = CombatState()
        player.varps = Mock(flush_changed=lambda: ())
        self.server._players[1] = player
        self.inv = _get_inv(player)
        self.inv[0] = (995, 100000)

    def send(self, packet):
        prot, payload = packet
        self.player.incoming_packets.append((prot[0], payload))
        self.inputs.process(self.player)
        self.inputs.logout_process.queue_logout.assert_not_called()

    def open(self):
        self.player._collision_ref = None
        self.send(client_encoders.oploc(5, 1816, 3066, 10253))
        process_interaction(self.player, Mock(), self.bus, self.server.tick)
        self.assertTrue(self.player.ui.contains_modal(219))

    def pick(self, *rows):
        for row in rows:
            self.send(client_encoders.resume_pause_button(219 << 16 | 1, row))

    def string(self, text):
        self.send((ClientProt.RESUME_P_STRINGDIALOG, text.encode() + b"\0"))

    def create(self, owner, access="private", code=None):
        result, session, _ = self.manager.create(owner, "fixture", 100, access=access, code=code)
        self.assertEqual(result, "created")
        return session

    def hosted(self):
        """The owner can rejoin only while another player keeps the lair open."""
        session = self.create(self.player)
        guest = self.visitor("Guest")
        guest.cur_x, guest.cur_z, guest.cur_level = kbd.LAIR
        self.manager.finalize_entry(guest, session)
        self.manager.leave(self.player, session)
        return session

    def finish_death(self, npc):
        from api.combat.death.npc_death import process_deaths

        npc.dead = True
        npc.hp = 0
        defs = {npc.type_id: SimpleNamespace(respawn_ticks=2)}
        process_deaths(self.server, defs, (), [npc])

    def test_destroy_during_dispatch_cancels_due_and_future_owned_work(self):
        session = self.create(self.player)
        other = self.friend("private")
        events = []

        def end():
            self.manager.destroy(session)
            self.manager.schedule(1, lambda: events.append("late"), session=session)
            self.manager.schedule(0, lambda: events.append("next"))

        other.players["friend"].cur_x, other.players["friend"].cur_z = kbd.LAIR[:2]
        self.manager.schedule(1, end, session=session)
        self.manager.schedule(1, lambda: events.append("room"), session=session)
        self.manager.schedule(1, lambda: events.append("session"), session=session)
        self.manager.schedule(50, lambda: events.append("later"), session=session)
        self.manager.schedule(50, lambda: events.append("retry"), session=session)
        self.manager.schedule(1, lambda: events.append("cleanup"))
        self.manager.schedule(2, lambda: events.append("other"), session=other)
        self.manager.process_tick(101)
        self.assertEqual(events, ["cleanup"])
        self.manager.process_tick(102)
        self.assertEqual(events, ["cleanup", "other", "next"])
        self.assertFalse(self.manager._scheduled)

    def test_callback_failure_does_not_block_other_due_actions(self):
        session = self.create(self.player)
        action = Mock()
        self.manager.schedule(1, Mock(side_effect=OSError("bad callback")), session=session)
        self.manager.schedule(1, action, session=session)
        with self.assertLogs("rsprox.instances.manager", "ERROR"):
            self.manager.process_tick(101)
        action.assert_called_once_with()

    def test_failed_reconciliation_skips_timer_until_next_tick(self):
        session = self.create(self.player)
        self.server._players[1] = self.player
        self.player.cur_x, self.player.cur_z = kbd.LAIR[:2]
        session.spec.time_limit_ticks = 500
        ticks = Mock()
        self.bus.subscribe_unbound("instance_time_tick", ticks)
        other = self.manager._new_area("unused", session.spec)
        other.players["missing"] = SimpleNamespace(username="missing", logged_in=False, private_area=None)
        with patch.object(session.spec, "boundary", side_effect=ValueError("bounds")):
            with self.assertLogs("rsprox.instances.manager", level="ERROR"):
                self.manager.process_tick(101)
        self.assertFalse(other.occupants)
        ticks.assert_not_called()
        self.assertIs(self.manager.session_for_player(self.player), session)
        self.manager.process_tick(102)
        self.assertEqual(ticks.call_args.kwargs["elapsed_ticks"], 2)

    def test_timer_failure_does_not_block_grace_reset_or_process_retired_room(self):
        session = self.create(self.player)
        self.server._players[1] = self.player
        self.player.cur_x, self.player.cur_z = kbd.LAIR[:2]
        session.spec.time_limit_ticks = 500
        retired = self.manager._new_area("unused", session.spec)
        other = self.manager._new_area("unused", session.spec)
        for room in (retired, other):
            room.spec.grace_ticks = 1
            room.enter_grace(100)

        def fail(**kwargs):
            self.manager.destroy(retired)
            raise RuntimeError("timer")

        self.bus.subscribe_unbound("instance_time_tick", fail)
        with self.assertLogs("rsprox.instances.manager", level="ERROR"):
            self.manager.process_tick(101)
        self.assertIsNone(self.manager.session_for_id(retired.id))
        self.assertEqual(retired.state, instance_manager.GRACE)
        self.assertTrue(other.destroyed)
        self.assertFalse(self.manager.npcs.members(other.id))

    def test_grace_exit_retries_only_if_player_is_still_inside(self):
        session = self.create(self.player)
        self.server._players[1] = self.player
        self.player.cur_x, self.player.cur_z = kbd.LAIR[:2]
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
                self.manager.process_tick(tick)
            self.assertIn("movement", logs.output[0])
            self.assertIs(self.manager.session_for_player(self.player), session)
            leave.assert_not_called()
            self.regions.free.assert_not_called()
        self.manager.process_tick(103)
        self.assertEqual(self.jump.call_count, 2)
        leave.assert_called_once()
        self.assertTrue(session.destroyed)
        self.assertIsNone(self.manager.session_for_player(self.player))

    def test_failed_view_release_retires_owner_and_continues_reconciliation(self):
        first = self.create(self.player)
        second = self.friend("private")
        # Both visitors have moved outside before the same reconciliation pass.
        with patch.object(first.loc_world, "close_private_view", side_effect=[OSError("release"), None]) as close:
            with self.assertLogs("rsprox.instances.manager", "ERROR"):
                self.manager.process_tick(101)
            self.assertFalse(self.manager.owner_index or self.manager.sessions)
            self.assertTrue(second.destroyed)
            self.manager.process_tick(102)
            self.assertEqual(close.call_count, 2)
        self.assertFalse(self.manager.npcs.members(first.id))

    def test_destroy_survives_failed_encounter_close(self):
        from api.bosses.runtime.encounter_registry import EncounterRegistry
        from api.bosses.runtime.instance_encounter import InstanceEncounter

        registry = EncounterRegistry()
        self.enterContext(patch.object(current_world(), "encounters", registry))
        instance = self.create(self.player)
        world, npcs = self.server.npc_world, self.manager.npcs
        boss, = npcs.members(instance.id)
        other = npcs.spawn_at(instance, 239, 6401, 6401)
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
        self.assertTrue(instance.destroyed)
        self.assertIsNone(self.manager.session_for_player(self.player))

    def test_lair_respawns_until_destroy_cancels_pending_return(self):
        instance = self.create(self.player)
        world, npcs = self.server.npc_world, self.manager.npcs
        boss, = npcs.members(instance.id)
        self.assertEqual((boss.cur_x, boss.cur_z), kbd.SPAWN)
        self.assertEqual(boss.wander_radius, 0)
        self.assertEqual(instance.boss_fight_start_tick, 100)
        self.finish_death(boss)
        self.assertIsNone(world.get(boss.index))
        self.assertEqual(npcs.instance_id(boss), instance.id)
        self.assertIsNone(instance.boss_fight_start_tick)
        self.assertFalse(npcs.is_live(instance, boss))
        world.process_world_main(2)
        world.process_tick()
        self.assertIs(world.get(boss.index), boss)
        self.assertTrue(npcs.is_live(instance, boss))
        self.finish_death(boss)
        self.manager.destroy(instance)
        world.process_world_main(4)
        world.process_tick()
        self.assertIsNone(world.get(boss.index))
        self.assertIsNone(npcs.instance_id(boss))
        self.assertFalse(world._region_index)
        self.assertFalse(world._zone_index)
        self.assertFalse(world._active_npcs)
        self.assertFalse(world._pending_npcs)
        self.assertFalse(world._changed_npcs)
        self.assertIsNone(npcs.spawn_at(instance, 239, 6401, 6401))
        self.assertTrue(instance.destroyed)

    def test_kill_time_and_damage_credit_restart_on_each_lair_respawn(self):
        self.server._players[1] = self.player
        instance = self.create(self.player)
        self.manager.finalize_entry(self.player, instance)
        boss, = self.manager.npcs.members(instance.id)
        world = self.server.npc_world
        self.manager._mes = mes = Mock()

        def kill(tick, damage):
            self.server.tick = tick
            world.process_world_main(tick)
            if damage:
                self.manager.record_damage(boss, self.player, damage)
            self.finish_death(boss)
            world.process_world_main(tick + 2)
            world.process_tick()

        kill(120, 1)
        mes.assert_called_once_with(self.player, "<col=008000>Kill time: 12 seconds - a new personal best!</col>")
        mes.reset_mock()
        kill(128, 0)
        mes.assert_not_called()
        kill(140, 3)
        mes.assert_called_once_with(self.player, "<col=008000>Kill time: 6 seconds - a new personal best!</col>")
        mes.reset_mock()
        kill(162, 2)
        mes.assert_called_once_with(self.player, "Kill time: 12 seconds. Your personal best remains 6 seconds.")
        mes.reset_mock()
        kill(6165, 1)
        self.assertIn("too long", mes.call_args.args[1])
        self.assertEqual(self.manager.kill_bests, {("owner", "fixture"): 10})

    def test_disabled_timer_skips_personal_bests(self):
        self.server._players[1] = self.player
        with patch.object(instance_settings.get_settings("fixture"), "record_kill_time", False):
            session = self.create(self.player)
        boss, = self.manager.npcs.members(session.id)
        self.manager.record_damage(boss, self.player, 5)
        self.finish_death(boss)
        self.assertIsNone(session.boss_fight_start_tick)
        self.assertFalse(self.manager.kill_bests)

    def test_arena_and_grace_warn_independently_once_per_threshold(self):
        self.server._players[1] = self.player
        session = self.create(self.player)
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
            self.assertIsNone(npcs.spawn_at(instance, 239, 2271, 4694))
        self.assertEqual(npcs.members(instance.id), (boss,))
        self.assertEqual(world.npcs_in_range(boss.cur_x, boss.cur_z, 0, area=instance), [boss])
        npcs.remove(instance, boss)
        npcs.remove(instance, boss)
        self.assertFalse(npcs.members(instance.id))
        self.assertFalse(world.npcs_in_range(boss.cur_x, boss.cur_z, 0, area=instance))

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
        self.manager.process_tick(101)
        self.assertEqual(sleeping.anim_id, 7950)
        self.manager.process_tick(107)
        rising, = npcs.members(instance.id)
        self.assertEqual(rising.type_id, RISING_VORKATH)
        self.server.tick = 108
        self.manager.process_tick(108)
        awake, = npcs.members(instance.id)
        self.assertEqual(awake.type_id, AWAKE_VORKATH)
        self.assertIs(awake, sleeping)
        self.server.combat_system.engage_npc.assert_not_called()
        self.server.tick = 114
        self.manager.process_tick(114)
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
        self.manager.process_tick(106)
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
            self.manager.process_tick(103)
        self.assertEqual(world.live_loc_is(x, z, 0, 32000)[0], 10)
        current = world.place_loc(x, z, 0, 32000, 10, 0, duration=8)
        self.manager.npcs.remove(instance, boss)
        self.manager.process_tick(104)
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
            self.manager.process_tick(102)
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
                self.manager.process_tick(tick)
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
            self.manager.process_tick(106)
            self.assertTrue(self.manager.npcs.is_live(instance, add))
            self.assertFalse(player.combat.incoming_hits)
            self.assertFalse(effect.encounter.invulnerable)
            return
        add.cur_x = player.cur_x + 1
        self.manager.process_tick(106)
        self.assertFalse(player.combat.incoming_hits)
        self.server.tick = 107
        self.manager.process_tick(107)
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
            npcs.spawn_group(instance, [(239, 2271, 4694), (240, 2272, 4694)], tick=120)
        self.assertEqual(npcs.members(instance.id), (original,))
        self.assertEqual(world.npcs, {original.index: original})
        self.assertEqual(instance.boss_fight_start_tick, 100)

    def test_start_listener_failure_releases_unpaid_instance(self):
        def abort(**_):
            raise RuntimeError("start cancelled")

        self.bus.subscribe_unbound("instance_started", abort)
        with self.assertRaisesRegex(RuntimeError, "start cancelled"):
            self.manager.create(self.player, "fixture", 100)
        self.assertEqual(self.inv[0], (995, 100000))
        self.assertFalse(self.manager.sessions)
        self.assertFalse(self.manager.owner_index)
        self.regions.free.assert_not_called()

    def pending_friend_entry(self):
        session = self.friend("friends")
        session.spec.max_players = 2
        with patch.object(self.script, "enter_transition") as transition:
            self.open()
            self.pick(2)
            self.string("friend")
        return session, transition.call_args.args[1]

    def test_delayed_entry_rechecks_capacity_before_jump(self):
        session, enter = self.pending_friend_entry()
        other = self.visitor("Other")
        self.manager.finalize_entry(other, session)
        enter()
        self.jump.assert_not_called()
        self.assertIsNone(self.manager.session_for_player(self.player))
        self.assertEqual(session.occupants, {"friend", "other"})

    def test_delayed_entry_rechecks_grace_before_jump(self):
        session, enter = self.pending_friend_entry()
        session.enter_grace(101)
        enter()
        self.jump.assert_not_called()
        self.assertIsNone(self.manager.session_for_player(self.player))
        self.assertEqual(session.occupants, {"friend"})

    def test_listener_that_ends_creation_cannot_charge_owner(self):
        def end(instance_id, **_):
            self.manager.destroy(self.manager.session_for_id(instance_id))

        self.bus.subscribe_unbound("instance_started", end)
        result = self.manager.create(self.player, "fixture", 100)
        self.assertEqual(result[0], "failed")
        self.assertEqual(self.inv[0], (995, 100000))
        self.assertFalse(self.manager.sessions)
        self.regions.free.assert_not_called()

    def test_pending_respawn_is_owned_but_cannot_hold_grace_open(self):
        session = self.create(self.player)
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

    def test_partial_lair_spawn_releases_the_unpaid_area(self):
        world = self.server.npc_world
        self.enterContext(patch("engine.game.npc_world.MAX_NPC_INDEX", 1))
        spec = instance_settings.get_settings("fixture")
        with patch.object(spec, "npc_spawns", spec.npc_spawns * 2):
            self.open()
            with self.assertLogs("rsprox.npcworld", level="WARNING"):
                self.pick(1, 1, 1)
        self.assertEqual(self.inv[0], (995, 100000))
        self.assertFalse(world.npcs)
        self.assertFalse(self.manager.sessions)
        self.assertFalse(self.manager.owner_index)
        self.regions.free.assert_not_called()
        self.jump.assert_not_called()

    def test_failed_entry_preserves_exact_slots_without_inventory_updates(self):
        self.inv[0] = None
        self.inv[17] = (995, 50000)
        with patch("api.player_output.output._send_inv") as send, patch.object(
                self.manager.npcs, "spawn_group", return_value=None):
            self.assertEqual(self.manager.create(self.player, "fixture", 100)[0], "failed")
            self.assertIsNone(self.inv[0])
            self.assertEqual(self.inv[17], (995, 50000))
            send.assert_not_called()

    def test_fee_rechecks_backpack_after_start_event_and_releases_room_on_shortfall(self):
        bank = get_inv(self.player, INV_BANK)
        bank[0] = (995, 100000)

        def spend(**_):
            self.inv[0] = (995, 49999)

        self.bus.subscribe_unbound("instance_started", spend)
        result = self.manager.create(self.player, "fixture", 100)
        self.assertEqual(result[0], "failed")
        self.assertEqual(self.inv[0], (995, 49999))
        self.assertEqual(bank[0], (995, 100000))
        self.assertFalse(self.manager.sessions)
        self.assertFalse(self.server.npc_world.npcs)
        self.regions.free.assert_not_called()

    def test_full_inventory_is_debited_once_after_successful_spawn(self):
        for slot in range(1, len(self.inv)):
            self.inv[slot] = (4151, 1)
        with patch("api.player_output.output._send_inv") as send:
            instance = self.hosted()
            self.assertEqual(self.inv[0], (995, 50000))
            self.assertEqual(self.manager.join(self.player, instance)[0], "joined")
            send.assert_called_once()
        self.assertEqual(self.inv[0], (995, 50000))
        self.assertTrue(all(item == (4151, 1) for item in list(self.inv)[1:]))

    def reserve(self, ticks=5):
        spec = instance_settings.get_settings("fixture")
        spec.destroy_when_empty = False
        spec.reclaim_ticks = ticks
        area = self.create(self.player)
        self.assertEqual(self.manager.leave(self.player, area, 101), kbd.OUTSIDE)
        self.assertEqual(area.state_deadline, 101 + ticks)
        return area

    def test_reclaim_replaces_boss_and_resets_only_after_successful_allocation(self):
        area = self.reserve()
        boss, = self.manager.npcs.members(area.id)
        area.damage_contributions.record_player("owner", 12)
        area.time_warnings_sent.add(100)
        self.server.tick = 102
        with patch("engine.game.npc_world.MAX_NPC_INDEX", len(self.server.npc_world.npcs)):
            with self.assertLogs("rsprox.npcworld", level="WARNING"):
                self.assertEqual(self.manager.join(self.player, area)[0], "failed")
        self.assertEqual(self.manager.npcs.members(area.id), (boss,))
        self.assertTrue(self.manager.npcs.is_live(area, boss))
        self.assertEqual((area.started_at_tick, area.boss_fight_start_tick, area.state_deadline), (100, 100, 106))
        self.assertEqual(area.damage_contributions.total_damage(), 12)
        self.assertFalse(area.players)
        self.server.tick = 105
        self.assertEqual(self.manager.join(self.player, area)[0], "joined")
        replacement, = self.manager.npcs.members(area.id)
        self.assertIsNot(replacement, boss)
        self.assertIsNone(self.manager.npcs.instance_id(boss))
        self.assertEqual((area.started_at_tick, area.boss_fight_start_tick), (105, 105))
        self.assertFalse(area.time_warnings_sent)
        self.assertTrue(area.damage_contributions.is_empty)
        self.assertIsNone(area.state_deadline)
        self.assertEqual(self.inv[0], (995, 50000))
        self.assertIs(self.player.private_area, area)

    def test_reclaim_expires_at_the_deadline_even_before_controller_dispatch(self):
        area = self.reserve()
        self.manager.process_tick(105)
        self.assertFalse(area.destroyed)
        self.assertEqual(self.manager.join(self.player, area, 106)[0], "failed")
        self.manager.process_tick(106)
        self.assertTrue(area.destroyed)
        self.assertFalse(self.manager.owner_index or self.manager.sessions or self.server.npc_world.npcs)

    def test_reconciliation_uses_dispatch_tick_and_logout_uses_the_world_clock(self):
        area = self.reserve()
        self.assertEqual(self.manager.join(self.player, area, 102)[0], "joined")
        # Owner still outside. Keep the simulation clock distinct from the fixture clock.
        self.manager.process_tick(103)
        self.assertEqual(area.state_deadline, 108)
        self.server.tick = 104
        self.assertEqual(self.manager.join(self.player, area)[0], "joined")
        self.manager.handle_logout(self.player)
        self.assertEqual(area.state_deadline, 109)
        self.assertEqual((self.player.cur_x, self.player.cur_z, self.player.cur_level), kbd.OUTSIDE)
        self.manager.process_tick(109)
        self.assertTrue(area.destroyed)

    def test_outside_logout_cancels_only_the_current_owners_empty_reservation(self):
        area = self.reserve()
        replacement = self.visitor(self.player.username)
        self.server._players[self.player.player_index] = replacement
        self.manager.handle_logout(self.player)
        self.assertFalse(area.destroyed)
        self.manager.handle_logout(replacement)
        self.assertTrue(area.destroyed)
        self.assertFalse(self.manager.owner_index or self.manager.sessions)

    def test_expired_arena_does_not_restart_and_grace_keeps_its_own_deadline(self):
        area = self.reserve()
        area.mark_arena_expired()
        area.mark_grace_pending()
        boss, = self.manager.npcs.members(area.id)
        self.assertEqual(self.manager.join(self.player, area, 102)[0], "joined")
        self.assertEqual(self.manager.npcs.members(area.id), (boss,))
        self.assertEqual(area.started_at_tick, 100)
        self.assertTrue(area.grace_pending)
        area.spec.grace_ticks = 10
        area.enter_grace(103)
        self.manager.leave(self.player, area, 104)
        self.manager.cancel_pending_entry(self.player)
        self.assertEqual(area.state_deadline, 113)
        self.assertEqual(self.manager.join(self.player, area, 105)[0], "failed")
        self.manager.process_tick(112)
        self.assertFalse(area.destroyed)
        self.manager.process_tick(113)
        self.assertTrue(area.destroyed)

    def test_only_successful_join_elsewhere_releases_reservation(self):
        area = self.reserve()
        other = self.friend("private")
        self.assertEqual(self.manager.join(self.player, other, 102)[0], "failed")
        self.assertFalse(area.destroyed)
        other.access = "friends"
        self.assertEqual(self.manager.join(self.player, other, 103)[0], "joined")
        self.assertTrue(area.destroyed)
        self.assertIs(self.player.private_area, other)
        self.assertEqual(other.occupants, {"friend", "owner"})

    def test_restart_listener_cannot_reopen_room_or_strand_a_cancelled_start(self):
        area = self.reserve()
        results = []

        def interrupt(**_):
            results.append(self.manager.join(self.player, area)[0])
            self.player.cur_x += 1

        self.bus.subscribe_unbound("instance_started", interrupt)
        self.assertEqual(self.manager.join(self.player, area, 102)[0], "failed")
        self.assertEqual(results, ["failed"])
        self.assertTrue(area.destroyed)
        self.assertFalse(self.manager.sessions or self.manager.owner_index or self.server.npc_world.npcs)

    def test_deferred_spawn_uses_first_attachment_and_never_charges_on_failure(self):
        instance_settings.get_settings("fixture").spawn_on_first_join = True
        observed = []
        self.bus.subscribe_unbound("instance_player_join", lambda instance_id, **_: observed.append(
            self.manager.npcs.members(instance_id)))
        with patch.object(self.manager.npcs, "spawn_group", return_value=None):
            self.assertEqual(self.manager.create(self.player, "fixture", 100)[0], "failed")
        self.assertIsNone(self.player.private_area)
        self.assertFalse(self.manager.sessions or self.manager.owner_index)
        self.assertEqual(self.inv[0], (995, 100000))
        area = self.create(self.player, "friends")
        boss, = self.manager.npcs.members(area.id)
        self.assertEqual(self.manager.join(self.visitor("Guest"), area)[0], "joined")
        self.assertEqual(observed, [(), (), (boss,)])
        self.assertEqual(self.manager.npcs.members(area.id), (boss,))
        self.assertEqual(self.inv[0], (995, 50000))

    def test_rejoin_at_npc_capacity_preserves_the_living_boss_and_timer(self):
        instance = self.hosted()
        boss, = self.manager.npcs.members(instance.id)
        with patch("engine.game.npc_world.MAX_NPC_INDEX", len(self.server.npc_world.npcs)):
            self.assertEqual(self.manager.join(self.player, instance)[0], "joined")
        self.assertIs(self.server.npc_world.get(boss.index), boss)
        self.assertEqual(self.manager.npcs.instance_id(boss), instance.id)
        self.assertEqual(instance.boss_fight_start_tick, 100)
        self.assertEqual(instance.occupants, {"owner", "guest"})

    def test_join_cannot_restart_an_area_during_final_departure(self):
        instance = self.create(self.player)
        results = []
        self.bus.subscribe_unbound("instance_player_leave", lambda **_: results.append(
            self.manager.join(self.player, instance)[0]))
        self.manager.leave(self.player, instance)
        self.assertEqual(results, ["failed"])
        self.assertTrue(instance.destroyed)
        self.assertFalse(self.manager.sessions or self.manager.owner_index or self.server.npc_world.npcs)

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

    def test_edit_cannot_change_a_destroyed_session(self):
        owned = self.hosted()
        self.open()
        self.pick(2)
        guest = owned.players["guest"]
        self.manager.destroy(owned)
        self.jump.assert_called_once_with(guest, *kbd.OUTSIDE)
        self.jump.reset_mock()
        self.pick(3)
        self.assertEqual((owned.access, owned.access_code), ("private", None))
        self.jump.assert_not_called()

    def test_confirm_charges_once_and_attaches_before_jump(self):
        def jump(player, x, z, plane):
            self.assertIsNotNone(self.manager.session_for_player(player))
            self.assertEqual((x, z, plane), kbd.LAIR)

        self.jump.side_effect = jump
        self.open()
        self.pick(1, 3)
        self.assertEqual(self.inv[0], (995, 100000))
        self.regions.allocate.assert_not_called()
        self.server.tick = 104
        self.pick(1, 1)
        self.jump.assert_called_once()
        session = self.manager.session_for_player(self.player)
        self.assertEqual((session.access, len(session.access_code), session.started_at_tick), ("code", 4, 104))
        self.assertEqual(session.occupants, {"owner"})
        self.assertEqual(self.inv[0], (995, 50000))

    def test_cancel_or_interrupt_creation_does_not_charge(self):
        for reason in ("menu", "access", "decline", "replace", "delay", "moved", "logout"):
            with self.subTest(reason=reason):
                self.open()
                if reason == "menu":
                    self.pick(4)
                elif reason == "access":
                    self.pick(1, 4)
                else:
                    self.pick(1, 2)
                    if reason == "decline":
                        self.pick(2)
                    elif reason == "replace":
                        dialogs.mesbox(self.player, "Replacement", None)
                        self.pick(1)
                        self.assertTrue(self.player.ui.contains_modal(229))
                        ui_api.clear_chat_dialog(self.player)
                    elif reason == "delay":
                        delay(self.player, 2)
                        self.pick(1)
                        delay(self.player, 0)
                    elif reason == "moved":
                        self.player.cur_x += 1
                        self.pick(1)
                        self.player.cur_x -= 1
                    else:
                        PlayerLogoutProcess({1: self.player}, Mock()).queue_logout(self.player)
                self.assertIsNone(self.player.pending_chat)
                self.assertEqual(self.inv[0], (995, 100000))
                self.regions.allocate.assert_not_called()
                self.jump.assert_not_called()

    def test_reconcile_uses_boundary_and_plane(self):
        for destination in ((2239, 4672, 0), (2271, 4680, 1)):
            session = self.create(self.player)
            telejump(self.player, 2303, 4735, 0)
            self.manager.process_tick(101)
            self.assertIs(self.manager.session_for_player(self.player), session)
            telejump(self.player, *destination)
            self.manager.process_tick(102)
            self.assertIsNone(self.manager.session_for_player(self.player))
            self.manager.destroy(session)

    def test_delayed_entry_cannot_enter_a_replacement_area(self):
        old, enter = self.pending_friend_entry()
        self.manager.destroy(old)
        replacement = self.friend("friends")
        enter()
        self.jump.assert_not_called()
        self.assertFalse(old.occupants)
        self.assertEqual(replacement.occupants, {"friend"})
        self.assertIsNone(self.manager.session_for_player(self.player))

    def test_join_elsewhere_preserves_guests_and_stale_leave_preserves_membership(self):
        owned = self.create(self.player)
        guest = self.visitor("Guest")
        self.manager.finalize_entry(guest, owned)
        self.manager.leave(self.player, owned)
        target = self.friend("friends")
        result = self.manager.join(self.player, target)
        self.assertEqual(result[0], "joined")
        self.script.complete_instance_entry(self.player, result)
        self.assertIs(self.manager.session_for_player(guest), owned)
        self.manager.leave(self.player, owned)
        self.assertIs(self.manager.session_for_player(self.player), target)

    def test_changed_fee_shortfall_and_allocation_refund(self):
        spec = replace(instance_settings.get_settings("fixture"))
        with patch.dict(instance_settings.SETTINGS, fixture=spec):
            self.open()
            self.pick(1, 1)
            spec.fee += 1
            self.pick(1)
            self.assertEqual(self.inv[0], (995, 100000))
        self.open()
        self.pick(1, 1)
        self.inv[0] = (995, 49999)
        self.pick(1)
        self.assertEqual(self.inv[0], (995, 49999))
        self.regions.allocate.assert_not_called()
        self.inv[0] = (995, 50000)
        self.open()
        with patch.object(self.manager.npcs, "spawn_group", return_value=None):
            self.pick(1, 1, 1)
        self.assertEqual(self.inv[0], (995, 50000))
        self.assertFalse(self.manager.sessions)
        self.jump.assert_not_called()

    def test_new_owner_or_membership_invalidates_confirmation(self):
        self.open()
        self.pick(1, 1)
        owned = self.create(self.player)
        self.pick(1)
        self.assertEqual(self.inv[0], (995, 50000))
        self.manager.destroy(owned)
        self.open()
        self.pick(1, 1)
        self.manager.finalize_entry(self.player, self.friend("friends"))
        self.pick(1)
        self.assertEqual(self.inv[0], (995, 50000))
        self.jump.assert_not_called()

    def test_edit_then_rejoin_only_the_original_session(self):
        owned = self.hosted()
        self.open()
        self.pick(2, 3)
        self.assertEqual(len(owned.access_code), 4)
        self.open()
        self.pick(2, 2)
        self.assertEqual((owned.access, owned.access_code), ("friends", None))
        self.open()
        guest = owned.players["guest"]
        self.manager.destroy(owned)
        self.jump.assert_called_once_with(guest, *kbd.OUTSIDE)
        self.jump.reset_mock()
        replacement = self.hosted()
        self.pick(1)
        self.jump.assert_not_called()
        self.open()
        self.pick(1)
        self.assertIs(self.manager.session_for_player(self.player), replacement)
        self.jump.assert_called_once()

    def visitor(self, name):
        index = len(self.server._players) + 1
        player = PlayerSession(name, index, None, None, None, Mock(), fully_ready=True,
                               packet_writer=Mock(), player_info_state=PlayerInfoState(index))
        player.combat = CombatState()
        player.cur_x, player.cur_z, player.cur_level = kbd.OUTSIDE
        self.server._players[index] = player
        return player

    def friend(self, access):
        friend = self.visitor("Friend")
        _get_inv(friend)[0] = (995, 50000)
        return self.create(friend, access, "ABCD" if access == "code" else None)

    def test_join_name_checks_access_and_handles_existing_menu(self):
        friend = self.friend("private")
        self.open()
        self.pick(2)
        self.string(" Friend ")
        self.jump.assert_not_called()
        self.hosted()
        friend.access = "friends"
        self.open()
        self.pick(3)
        self.string(" Friend ")
        self.assertIs(self.manager.session_for_player(self.player), friend)
        self.jump.assert_called_once()

    def test_code_superseded_by_name_main_modal_and_ownership_change(self):
        friend = self.friend("code")
        self.open()
        self.pick(3)
        name = Mock()
        dialogs.name_dialog(self.player, "Player", name)
        self.string("abcd")
        self.send(client_encoders.resume_namedialog("Owner"))
        self.send(client_encoders.resume_namedialog("Owner"))
        name.assert_called_once_with("Owner")
        self.open()
        self.pick(3)
        ui_api.if_open_main(self.player, 446)
        self.string("abcd")
        ui_api.close_modals(self.player)
        self.open()
        self.pick(3)
        owned = self.hosted()
        self.string("abcd")
        self.assertIs(self.manager.session_for_owner("owner"), owned)
        self.jump.assert_not_called()
        self.open()
        self.pick(4)
        self.string(" abcd ")
        self.string(" abcd ")
        self.assertIs(self.manager.session_for_player(self.player), friend)
        self.jump.assert_called_once()

    def test_typed_join_cancels_on_delay_or_logout(self):
        self.friend("code")
        self.open()
        self.pick(3)
        delay(self.player, 1)
        self.string("ABCD")
        delay(self.player, 0)
        self.string("ABCD")
        self.assertIsNone(self.player.pending_input)
        self.open()
        self.pick(3)
        self.assertEqual(self.player.pending_input.kind, "string")
        PlayerLogoutProcess({1: self.player}, Mock()).queue_logout(self.player)
        self.assertIsNone(self.player.pending_input)
        self.jump.assert_not_called()

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from api.instances.hook.instance_death_cleanup_hook import InstanceDeathCleanupHook
from api.instances.hook.instance_lifecycle_script import InstanceLifecycleScript
from api.instances.hook.instance_npc_damage_contributor import InstanceNpcDamageContributor
from api.instances.hook.instance_tick_script import InstanceTickScript
from api.instances.boss_instance_registry import BossInstanceRegistry
from api.areas.multiway import in_multiway
from api.instances.instance_manager import InstanceManager
from content.bosses.kbd.instance import KbdInstanceScript
from engine.events.event_bus import EventBus
from engine.game.map_clock import MapClock
from engine.game.npc_world import NpcWorld
from engine.plugin.scripts.script_context import script_context
from engine.process.player_logout_process import PlayerLogoutProcess


def world():
    player = SimpleNamespace(username="guest", slot_id=1, logged_in=True,
                             fully_ready=True, writer=Mock(), cur_level=0)
    bus = EventBus()
    backend = Mock()
    backend.add.return_value = SimpleNamespace(uid=1, base_x=10304, base_z=64)
    manager = InstanceManager(backend, {1: player}, bus, MapClock(10), NpcWorld(),
                              Mock(), Mock(), Mock(), mes=Mock(), do_telejump=Mock(),
                              take_fee=Mock(return_value=True), give_coins=Mock())
    for script in (InstanceTickScript(manager.world_clock, manager),
                   InstanceLifecycleScript(manager, manager.world_clock)):
        script.startup(script_context(bus))
    return manager, player


class InstanceLifecycleTest(TestCase):
    def test_private_exit_saved_once_before_disconnect(self):
        manager, player = world()
        status, room, tile = manager.create(player, "kbd", KbdInstanceScript.build_spec(), 10)
        self.assertEqual(status, "created")
        player.cur_x, player.cur_z, player.cur_level = tile
        manager.finalize_entry(player, room)
        self.assertTrue(in_multiway(player))
        events = []
        bus = manager.event_bus
        bus.subscribe_unbound("instance_player_logout", lambda session: events.append(
            manager.session_for_player(session).id))
        bus.subscribe_unbound("instance_player_leave", lambda **_: events.append("leave"))
        saving = Mock()
        saving.save.side_effect = lambda p: events.append((p.cur_x, p.cur_z, p.cur_level))
        logout = PlayerLogoutProcess(manager.players, Mock(), saving, bus)
        for _ in range(2):
            logout.queue_logout(player)
            logout.process()
        self.assertEqual(events, [room.id, "leave", room.spec.exit_coord])
        self.assertFalse(in_multiway(player))
        self.assertFalse(room.occupants)
        manager.tick_reclaim(room.state_deadline)
        self.assertFalse(manager.sessions)
        manager.region_repo.registry.unregister.assert_called_once_with(room.region)

    def test_failed_allocation_refunds_and_cancelled_transition_cannot_reenter(self):
        manager, player = world()
        backend = manager.region_repo
        backend.add.side_effect = RuntimeError("full")
        with self.assertLogs(level="WARNING"):
            self.assertEqual(manager.create(player, "kbd", KbdInstanceScript.build_spec(), 10)[0], "failed")
        manager._give_coins.assert_called_once_with(player, 50000)
        self.assertFalse(manager.owner_index)
        backend.add.side_effect = None
        script = KbdInstanceScript(manager, BossInstanceRegistry(), manager.world_clock)
        script.enter_transition = Mock()
        script.complete_instance_entry(player, manager.create(player, "kbd", KbdInstanceScript.build_spec(), 10))
        manager.handle_logout(player, 10)
        script.enter_transition.call_args.args[1]()
        manager._telejump.assert_not_called()
        self.assertFalse(manager.sessions)
        self.assertFalse(manager.npc_world.npcs)

    def test_public_room_survives_death_and_resets_on_reentry(self):
        manager, player = world()
        room = manager.create_server_owned("kbd", KbdInstanceScript.build_spec())
        self.assertEqual(manager.join(player, room, 10)[0], "joined")
        manager.finalize_entry(player, room)
        original, = manager.npcs_for_instance(room.id)
        hook = InstanceDeathCleanupHook(manager, manager.world_clock)
        leave = Mock()
        manager.event_bus.subscribe_unbound("instance_player_leave", leave)
        hook.cleanup(player)
        hook.cleanup(player)
        leave.assert_called_once()
        self.assertFalse(room.occupants)
        self.assertEqual(manager.join(player, room, 11)[0], "joined")
        self.assertIsNone(manager.instance_for_npc(original))
        manager.finalize_entry(player, room)
        self.assertEqual(manager.leave(player, room, 12), room.spec.exit_coord)

    def test_matching_slots_in_two_worlds_and_replacement_npc(self):
        a, player = world()
        b, other = world()
        _, first, _ = a.create(player, "kbd", KbdInstanceScript.build_spec(), 10)
        _, second, _ = b.create(other, "kbd", KbdInstanceScript.build_spec(), 10)
        npc, = a.npcs_for_instance(first.id)
        foreign, = b.npcs_for_instance(second.id)
        self.assertEqual(npc.slot_id, foreign.slot_id)
        for target in (npc, foreign):
            InstanceNpcDamageContributor(a).on_player_damage_npc(target, player, 7)
        self.assertEqual(first.damage_contributions.total_damage(), 7)
        self.assertEqual(second.damage_contributions.total_damage(), 0)
        events = []
        a.schedule(1, lambda: events.append("a"))
        b.schedule(1, lambda: events.append("b"))
        a.event_bus.publish_unbound("controller_main", tick=11)
        self.assertEqual(events, ["a"])
        replacement = a.create_server_owned("kbd", KbdInstanceScript.build_spec())
        a.npc_world.npcs[npc.slot_id] = foreign
        a.attach_npc(replacement.id, foreign)
        a.destroy(first)
        a.npc_world.despawn(npc, 20)
        self.assertIs(a.npc_world.get(npc.slot_id), foreign)
        self.assertEqual(a.instance_for_npc(foreign), replacement.id)

    def test_reused_login_slot_is_untouched(self):
        manager, old = world()
        saving = Mock()
        logout = PlayerLogoutProcess(manager.players, Mock(), saving, manager.event_bus)
        logout.queue_logout(old)
        replacement = SimpleNamespace(username=old.username)
        manager.players[1] = replacement
        _, room, _ = manager.create(replacement, "kbd", KbdInstanceScript.build_spec(), 10)
        manager.finalize_entry(replacement, room)
        logout.process()
        self.assertIs(manager.players[1], replacement)
        self.assertIs(manager.session_for_player(replacement), room)
        saving.save.assert_not_called()
        old.writer.close.assert_called_once()

    def test_kill_hook_releases_grace_pending_boss_before_respawn_queue(self):
        from api.combat.death.npc_death import process_deaths
        from api.combat.death.npc_death_hooks import NpcDeathHooks
        from api.instances.hook.instance_boss_death_hook import InstanceBossDeathHook
        from api.instances.instance_session import GRACE

        manager, player = world()
        _, room, _ = manager.create(player, "kbd", KbdInstanceScript.build_spec(), 10)
        manager.finalize_entry(player, room)
        room.mark_grace_pending()
        npc, = manager.npcs_for_instance(room.id)
        npc.hp = 0
        server = SimpleNamespace(bus=manager.event_bus, npc_world=manager.npc_world,
                                 npc_death_hooks=NpcDeathHooks(frozenset({InstanceBossDeathHook(manager, manager.world_clock)})))
        process_deaths(server, {npc.type_id: SimpleNamespace(respawn_ticks=2)}, player,
                       SimpleNamespace(deaths=[[npc, 1]]))
        self.assertEqual(room.state, GRACE)
        manager.npc_world.tick = 20
        manager.npc_world._process_respawns()
        self.assertFalse(manager.npc_world.npcs)

    def test_room_swap_protects_new_placement_and_rolls_back_failed_copy(self):
        from tests.test_region_registry import world as region_world

        manager, _ = world()
        loader, repo = region_world()
        manager.region_repo = repo
        room = manager.create_server_owned("kbd", KbdInstanceScript.build_spec())
        original = room.region
        self.assertEqual(repo.registry._pinned_uids, {original.uid})
        loader.load_square.side_effect = ValueError("missing map")
        with self.assertRaisesRegex(ValueError, "missing map"):
            manager.swap_region(room, [14160], (3522, 5124), src_levels=[0, 1])
        self.assertIs(room.region, original)
        self.assertTrue(repo.is_valid(original))
        self.assertEqual(repo.registry.region_count, 1)
        self.assertEqual(repo.registry._pinned_uids, {original.uid})
        loader.load_square.side_effect = None
        manager.swap_region(room, [14160], (3522, 5124), src_levels=[0, 1])
        self.assertFalse(repo.is_valid(original))
        self.assertTrue(repo.is_valid(room.region))
        self.assertEqual(repo.registry._pinned_uids, {room.region.uid})
        self.assertEqual(manager._enter_coord(room), (room.region.base_x + 2, room.region.base_z + 4, 0))
        manager.destroy(room)
        self.assertEqual(repo.registry.region_count, 0)
        self.assertFalse(repo.registry._pinned_uids)

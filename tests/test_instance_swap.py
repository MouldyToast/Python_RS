from engine.world import current_world
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.instances.instance_manager import InstanceManager
from api.instances.instance_region import InstanceRegionManager
from api.instances.instance_settings import InstanceSettings
from content.bosses.toa.instance import ToaInstanceScript, ROOMS
from content.bosses.toa.toa_mechanics import RaidState
from engine.events.event_bus import EventBus
from engine.game.ground_obj import GroundObjRegistry
from engine.game.loc_world import LocWorld
from engine.game.movement import telejump
from engine.game.npc_world import NpcWorld
from net.player_info import PlayerInfoState
from net.player_session import PlayerSession
from tests.test_instance_region import new_loader


class RoomReplacement(TestCase):
    def setUp(self):
        self.addCleanup(current_world().zone_updates.clear_pending)
        self.loader = new_loader()
        self.regions = InstanceRegionManager(self.loader)
        self.world = self.regions.loc_world = LocWorld(self.loader.collision, {})
        self.ground = self.regions.ground_objs = GroundObjRegistry()
        self.server = SimpleNamespace(npc_world=NpcWorld(), bus=EventBus(), tick=10, _players={})
        self.manager = InstanceManager(self.regions, self.server, mes=Mock())
        self.script = ToaInstanceScript()
        self.script.manager = self.manager
        spec = InstanceSettings("toa", [257], enter_coord=(65, 65), exit_coord=(3200, 3200, 0))
        s = self.session = self.manager._allocate_session("owner", spec, "friends")
        self.old = s.region
        s.toa_raid = RaidState([0, 0, 0], 0, ["owner", "guest"])
        s.toa_raid.current_room = "nexus"
        for i, name in enumerate(("owner", "guest"), 1):
            p = PlayerSession(name, i, None, None, None, Mock(), player_info_state=PlayerInfoState(i))
            self.server._players[i] = p
            telejump(p, *self.manager._enter_coord(s))
            self.manager.finalize_entry(p, s)
        self.left = Mock()
        self.server.bus.subscribe_unbound("instance_player_leave", self.left)
        self.events = []
        self.set_callbacks()
        self.boss = self.manager.npcs.spawn(s, 239, 65, 65)
        x, z = self.old.to_instance(65, 65)
        self.world.place_loc(x, z, 0, 46163, 10, 3)
        self.ground.add(995, 1, x, z)
        self.ground.schedule_drop(12, "owner", 995, x, z, 0, None)

    def advance(self):
        return self.script._go_to_room(self.session, "zebak")

    def check_retired(self):
        self.manager.tick_reclaim(12)
        self.assertFalse(self.manager.sessions or self.manager.owner_index or self.manager.player_index)
        self.assertFalse(self.session.occupants or self.manager.npcs.members(self.session.id))
        self.assertFalse(self.server.npc_world.npcs)
        self.assertIsNone(self.manager.npcs.instance_id(self.boss))
        self.assertEqual(self.left.call_count, 2)
        for p in self.server._players.values():
            self.assertEqual((p.cur_x, p.cur_z, p.cur_level), self.session.spec.exit_coord)
        self.assertEqual(self.regions.region_count, 0)
        self.assertFalse(self.manager._scheduled)
        self.assertFalse(self.regions._zone_copy or self.loader.collision.zone_count)
        self.assertFalse(list(self.world.visual_changes()) or current_world().zone_updates.pending)
        slots = [self.regions.allocate([257]) for _ in range(2)]
        self.assertEqual({r.slot for r in slots}, {0, 1})
        self.ground.tick(12)
        self.assertFalse(self.ground.find_at(*self.old.to_instance(65, 65)))
        for r in slots:
            self.regions.free(r)

    def test_failed_copy_allows_retry_and_only_hud_survives_success(self):
        self.loader.load_square.side_effect = [None, OSError("copy")]
        with self.assertLogs("rsprox.instances.manager", "WARNING"):
            self.assertFalse(self.advance())
        self.assertTrue(self.manager.npcs.is_live(self.session, self.boss))
        self.assertIs(self.session.region, self.old)
        self.assertEqual(self.regions.region_count, 1)
        self.manager.tick_reclaim(11)
        self.assertEqual(self.events, ["room", "hud"])
        self.set_callbacks()
        self.loader.load_square.side_effect = None
        self.assertTrue(self.advance())
        self.assertEqual(self.session.toa_raid.current_room, "zebak")
        self.assertEqual(self.session.region.slot, 1)
        self.assertEqual(self.session.spec.region_ids, list(ROOMS["zebak"].region_ids))
        self.manager.tick_reclaim(12)
        self.assertEqual(self.events, ["hud"])
        for p in self.server._players.values():
            self.assertIs(self.manager.session_for_player(p), self.session)
            self.assertEqual((p.cur_x, p.cur_z, p.cur_level), self.manager._enter_coord(self.session))
        self.manager.destroy(self.session)
        self.check_retired()

    def set_callbacks(self):
        self.events.clear()
        self.manager.schedule_in_region(self.session, 1, lambda: self.events.append("room"))
        self.manager.schedule(1, lambda: self.events.append("hud"), session=self.session)

    def test_partial_npc_deletion_retires_both_rooms(self):
        self.manager.npcs.spawn(self.session, 239, 66, 66)
        delete = self.server.npc_world.delete

        def fail_second(npc):
            if delete_mock.call_count == 2:
                raise RuntimeError("delete")
            delete(npc)

        with patch.object(self.server.npc_world, "delete", side_effect=fail_second) as delete_mock:
            with self.assertLogs("rsprox.instances.manager", "ERROR"):
                self.assertFalse(self.advance())
        self.check_retired()
        self.assertFalse(self.events)

    def test_release_failure_during_dispatch_retries_without_reviving_work(self):
        self.manager.schedule(0, self.advance, session=self.session)
        with patch.object(self.world, "clear_rect", side_effect=OSError("release")):
            with self.assertLogs("rsprox.instances.manager", "ERROR"):
                self.manager.tick_reclaim(10)
        self.assertFalse(self.manager.sessions)
        self.check_retired()
        self.assertFalse(self.events)

    def test_partial_jump_and_failed_exit_retry_only_remaining_player(self):
        jumps = []

        def jump(p, x, z, level):
            jumps.append(p)
            if len(jumps) in (2, 3):
                raise RuntimeError("jump")
            telejump(p, x, z, level)

        self.manager._telejump = jump
        with self.assertLogs("rsprox.instances.manager", "ERROR"):
            self.assertFalse(self.advance())
        self.assertEqual(self.session.toa_raid.current_room, "nexus")
        self.assertEqual(len(jumps), 4)
        self.check_retired()
        self.assertEqual(jumps[4:], [jumps[2]])
        self.assertFalse(self.events)

    def test_cleanup_does_not_pull_back_a_player_who_left_before_retry(self):
        owner = self.server._players[1]

        def exit_room(player, *destination):
            if player is owner:
                raise OSError("exit")
            telejump(player, *destination)

        with patch.object(self.manager, "_telejump", exit_room):
            with self.assertLogs("rsprox.instances.manager", "ERROR"):
                self.manager.destroy(self.session)
        self.assertTrue(self.regions.is_active(self.old))
        telejump(owner, 3100, 3100, 0)
        self.manager.tick_reclaim(11)
        self.assertEqual((owner.cur_x, owner.cur_z), (3100, 3100))
        self.assertFalse(self.manager._scheduled or self.regions.region_count or self.events)
        self.assertEqual(self.left.call_count, 2)

    def test_jump_raises_after_move_and_due_callbacks_are_invalidated(self):
        self.manager._scheduled.clear()
        self.manager.schedule(1, self.advance, session=self.session)
        self.set_callbacks()

        def jump(p, *destination):
            telejump(p, *destination)
            raise OSError("after movement")

        with patch.object(self.manager, "_telejump", jump):
            with self.assertLogs("rsprox.instances.manager", "ERROR"):
                self.manager.tick_reclaim(11)
        self.assertFalse(self.events or self.manager._scheduled)
        self.check_retired()

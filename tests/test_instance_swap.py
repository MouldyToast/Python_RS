"""A raid changes rooms without replacing its private area."""
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

from api.instances.instance_region import InstanceRegionManager
from content.bosses.toa import toa_scaling as scaling
from content.bosses.toa.encounter import Encounter
from content.bosses.toa.instance import PROJ_VOMIT, SPOT_VOMIT_PROJ, inside_tombs
from content.bosses.toa import toa_party
from engine.world import current_world
from engine.game.movement import telejump
from engine.game.player_queue import process_queues
from engine.process.player_build_area_processor import PlayerBuildAreaProcessor
from net.protocol_defs_r243 import ServerProt
from net.rebuild_r243 import npc_build_base
from tests import test_food


class RoomTravel(TestCase):
    @classmethod
    def setUpClass(cls):
        test_food.FoodTests.setUpClass()

    def setUp(self):
        # Use the same packet, queue, party and combat fixtures as raid deaths.
        f = self.f = test_food.FoodTests()
        self.addCleanup(f.doCleanups)
        f.setUp()
        self.owner = f.player
        self.guest = f.new_player("Guest", 2)
        self.enterContext(patch.object(InstanceRegionManager, "allocate", side_effect=AssertionError("copy")))
        self.ended = Mock()
        f.server.bus.subscribe_unbound("instance_ended", self.ended)

    def enter(self, *, solo=False, cached=False):
        self.area = self.f.enter_toa(member=None if solo else self.guest, cached=cached)
        self.manager = self.f.manager
        self.raid = self.area.toa_raid
        self.processor = PlayerBuildAreaProcessor(self.f.raid_loader)
        self.assertFalse(self.area.identity_regions)
        self.assertFalse(hasattr(self.area, "region"))

    def rebuild(self, player):
        player.packet_writer.reset_mock()
        self.processor.process(player)
        call, = player.packet_writer.send_raw.call_args_list
        packet, payload = call.args
        self.assertEqual(packet, ServerProt.REBUILD_NORMAL_V3)
        self.assertEqual(len(payload), 6)
        return npc_build_base(payload, instanced=False)

    def move(self, key, player=None):
        player = player or self.owner
        self.assertTrue(self.f.toa._go_to_room(self.area, key, player))
        self.f.finish_travel(player)

    @skipUnless(test_food.TEST_CACHE, test_food.CACHE_REQUIRED)
    def test_solo_all_rooms_ordinary_bases_and_visibility(self):
        self.owner.npc_info_state.render_distance = 18
        self.enter(solo=True, cached=True)
        entries = {
            "nexus": (3550, 5161, 0, 2, 0), "scabaras": (3522, 5279, 0, 0, 2),
            "kephri": (3535, 5408, 0, 0, 2), "apmeken": (3792, 5279, 0, 0, 2),
            "baba": (3792, 5408, 0, 0, 0), "het": (3698, 5279, 0, 0, 2),
            "akkha": (3696, 5407, 1, 0, 0), "crondis": (3954, 5279, 0, 0, 2),
            "zebak": (3958, 5407, 0, 0, 2), "wardens1": (3807, 5176, 1, 2, 0),
            "wardens2": (3935, 5168, 1, 2, 0), "tomb": (3680, 5170, 0, 0, 0),
        }
        self.assertEqual(entries, scaling.ENTRY_SPAWNS)
        p = self.owner
        for key, (x, z, level, dx, dz) in entries.items():
            with self.subTest(key=key):
                if key != "nexus":
                    self.move(key)
                self.assertIs(p.private_area, self.area)
                self.assertEqual(self.raid.member_room(p).room_key, key)
                if key == "wardens2":
                    x, z, dx = 3937, 5164, 0
                self.assertIn(p.cur_x, range(x, x + dx + 1))
                self.assertIn(p.cur_z, range(z, z + dz + 1))
                self.assertEqual(p.cur_level, level)
                base = self.rebuild(p)
                self.assertEqual(base, (3504, 5232) if key == "scabaras" else
                                 ((p.cur_x & ~7) - 48, (p.cur_z & ~7) - 48))
                if key == "zebak":
                    self.assertEqual(p.npc_info_state.render_distance, 124)
                    for x in (3898, 3934):
                        self.manager.npcs.spawn_at(self.area, 11738, x, 5408)
                self.track(p)
                actors = self.manager.npcs.members(self.area.id)
                self.assertEqual(len(actors), {"het": 1, "crondis": 1, "zebak": 2,
                                               "wardens1": 4, "tomb": 1}.get(key, 0))
                self.assertTrue(all(p.npc_info_state.tracks(n) for n in actors))
        self.f.click_osmumten(self.raid.room.exit_npc)
        self.rebuild(p)
        self.assertEqual(p.npc_info_state.render_distance, 18)
        self.assertTrue(self.area.destroyed)

    def track(self, player):
        player.npc_info_state.encode_tick(player.cur_x, player.cur_z, player.cur_level,
                                          self.f.server.npc_world, area=player.private_area)

    def test_bounds_planes_and_exclusions(self):
        for level in range(4):
            self.assertTrue(inside_tombs(3520, 5120, level))
            self.assertTrue(inside_tombs(3967, 5439, level))
        for x, z, level in ((3519, 5120, 0), (3968, 5120, 0), (3520, 5119, 0),
                            (3520, 5440, 0), (3520, 5120, 4), (3520, 5120, -1)):
            self.assertFalse(inside_tombs(x, z, level))
        for key, bounds in scaling.CHALLENGE_BOUNDS.items():
            level = scaling.ENTRY_SPAWNS[key][2]
            x, z = bounds["min"]
            self.assertTrue(scaling.inside_challenge_area(key, x, z, level))
            self.assertTrue(scaling.inside_challenge_area(key, *bounds["max"], level))
            self.assertFalse(scaling.inside_challenge_area(key, x - 1, z, level))
            self.assertFalse(scaling.inside_challenge_area(key, x, z, 1 - level))
        for x, z in ((3952, 5406), (3957, 5410), (3957, 5404), (3960, 5414)):
            self.assertFalse(scaling.inside_challenge_area("zebak", x, z))

    def test_late_reply_builds_once_and_releases_only_one_pin(self):
        self.enter()
        f, p, q = self.f, self.owner, self.guest
        f.raid_dialogs()
        f.raid_door(46155, 2, q)
        self.assertEqual(self.raid.current_room, "nexus")
        f.raid_door(46155, 2)
        self.assertEqual(self.rebuild(p), (3504, 5232))
        self.assertEqual(self.raid.member_room(q).room_key, "nexus")
        f.raid_door(46155, 2, q)
        self.assertEqual(self.rebuild(q), (3504, 5232))
        self.raid.room.stage = scaling.EncounterStage.COMPLETED
        f.raid_door(45337)
        with patch.object(f.toa, "_build_room", wraps=f.toa._build_room) as build:
            f.raid_door(45337, 2, q)
            self.assertNotEqual(self.rebuild(q), (3504, 5232))
            self.assertTrue(p.root_scene[3])
            self.assertFalse(q.root_scene[3])
            tile = q.cur_x, q.cur_z
            f.raid_reply(1)
            build.assert_called_once_with(self.area, "kephri")
            self.assertEqual((q.cur_x, q.cur_z), tile)
            self.assertNotEqual(self.rebuild(p), (3504, 5232))
            self.assertFalse(p.root_scene[3])

    def test_straggler_keeps_live_guide_and_cannot_rebuild_hall(self):
        self.enter()
        self.f.move_party(self.area, "akkha")
        self.raid.room.stage = scaling.EncounterStage.COMPLETED
        self.f.toa.travel.spawn_osmumten(self.area)
        guide = self.raid.room.exit_npc
        self.f.click_osmumten(guide)
        hall = self.raid.room
        self.assertEqual(hall.room_key, "nexus")
        self.assertTrue(self.manager.npcs.is_live(self.area, guide))
        self.assertEqual(self.guest.cur_level, 1)
        self.f.toa.travel.osmumten(self.guest, guide)
        self.f.finish_travel(self.guest)
        self.assertIs(self.raid.member_room(self.guest), hall)
        self.assertFalse(self.manager.npcs.is_live(self.area, guide))

    def test_overlapping_areas_and_public_observer(self):
        self.enter(solo=True)
        f = self.f
        f.server._players[2] = self.guest
        f.toa.on_enter_object(self.guest)
        f.finish_travel(self.guest)
        other = self.guest.private_area
        self.assertIsNot(other, self.area)
        f.move_party(self.area, "het")
        f.move_party(other, "het")
        public = f.new_player("Public", 3)
        for player in (self.owner, self.guest, public):
            telejump(player, 3680, 5280, 0)
            self.track(player)
        seal, = self.manager.npcs.members(self.area.id)
        self.assertTrue(self.owner.npc_info_state.tracks(seal))
        self.assertFalse(self.guest.npc_info_state.tracks(seal))
        self.assertFalse(public.npc_info_state.tracks(seal))
        self.assertFalse(f.toa._go_to_room(self.area, "tomb", self.guest))
        observers = {1: self.owner, 2: self.guest, 3: public}
        for player in observers.values():
            player.build_center_x, player.build_center_z = 3680, 5280
            player.packet_writer.reset_mock()
        with patch.object(current_world(), "_players", observers):
            f.toa._send_ground_proj(self.area, seal, SPOT_VOMIT_PROJ, PROJ_VOMIT, 3680, 5280)
        self.owner.packet_writer.send_raw.assert_called_once()
        self.guest.packet_writer.send_raw.assert_not_called()
        public.packet_writer.send_raw.assert_not_called()
        tile = 3680, 5280, 0
        ground = f.server.ground_objs
        drop = ground.add(995, 1, *tile, area=self.area)
        self.assertFalse(ground.find_at(*tile, area=other))
        self.assertFalse(ground.find_at(*tile))
        self.assertIn(drop, ground.find_at(*tile, area=self.area))
        self.manager.handle_logout(self.owner, f.server.tick)
        self.assertFalse(ground.find_at(*tile, area=self.area))
        self.assertIs(self.guest.private_area, other)
        self.assertFalse(other.destroyed)

    def test_retry_rejects_stale_actions_and_keeps_raid_work(self):
        self.enter()
        self.move("crondis")
        state = self.raid.game_state["crondis"]
        encounter = Encounter(self.manager, self.area, state)
        old, fresh, hud = Mock(), Mock(), Mock()
        encounter.schedule(1, old, cleanup=True)
        self.manager.schedule(1, hud, session=self.area)
        self.raid.record_wipe()
        encounter.schedule(1, fresh, cleanup=True)
        self.manager.tick_reclaim(self.f.server.tick + 1)
        old.assert_not_called()
        fresh.assert_called_once()
        hud.assert_called_once()

    def test_wardens_handover_and_reward_crystal(self):
        self.enter()
        self.f.move_party(self.area, "wardens1")
        self.raid.room.stage = scaling.EncounterStage.COMPLETED
        ghost = self.raid.get_player("guest")
        ghost.is_ghost = True
        self.f.raid_door(45579, player=self.guest)
        self.assertEqual(self.raid.current_room, "wardens1")
        self.f.raid_door(45579)
        self.assertEqual((self.owner.cur_x, self.owner.cur_z, self.owner.cur_level), (3937, 5164, 1))
        self.f.raid_door(45579, player=self.guest)
        self.assertIn(self.guest.cur_x, range(3935, 3938))
        self.assertEqual((self.guest.cur_z, self.guest.cur_level), (5168, 1))
        self.assertTrue(ghost.is_ghost)
        self.raid.room.stage = scaling.EncounterStage.COMPLETED
        self.f.raid_door(45579)
        self.assertEqual(self.raid.current_room, "tomb")
        self.assertEqual(self.raid.room.exit_npc.type_id, 11689)

    def test_failed_last_exit_retries_the_jump_without_closing_twice(self):
        self.enter(solo=True)
        view = self.area.loc_world
        with patch.object(view, "close_private_view", wraps=view.close_private_view) as close:
            with patch.object(self.manager, "_telejump", side_effect=OSError), self.assertLogs(level="ERROR"):
                self.f.toa.default_leave_flow(self.owner)
            self.retired()
            close.assert_called_once()
        self.assertEqual((self.owner.cur_x, self.owner.cur_z, self.owner.cur_level), self.area.spec.exit_coord)

    def test_logout_during_fade_and_reused_login(self):
        self.enter()
        p = self.owner
        self.f.toa._go_to_room(self.area, "het", p)
        for _ in range(3):
            process_queues(p)
        self.assertEqual(self.raid.current_room, "nexus")
        self.manager.handle_logout(p, self.f.server.tick)
        new = self.f.new_player(p.username, p.player_index)
        self.f.server._players[p.player_index] = new
        for _ in range(4):
            process_queues(p)
        self.assertEqual(self.raid.current_room, "nexus")
        self.assertIsNone(self.manager.session_for_player(new))
        self.assertEqual((p.cur_x, p.cur_z, p.cur_level), self.area.spec.exit_coord)
        self.ended.assert_not_called()
        self.manager.handle_logout(self.guest, self.f.server.tick)
        self.ended.assert_called_once()

    def test_fade_cancellation_and_arrival_before_hud(self):
        self.enter(solo=True)
        p = self.owner
        with patch.object(toa_party, "open_raid_hud") as hud:
            self.f.toa._go_to_room(self.area, "scabaras", p)
            telejump(p, 3550, 5156, 0)
            self.assertFalse(p.ui.contains_overlay(174))
            self.f.toa._go_to_room(self.area, "het", p)
            for _ in range(3):
                process_queues(p)
            self.assertEqual(self.raid.current_room, "nexus")
            process_queues(p)
            self.assertEqual(self.raid.current_room, "het")
            self.assertEqual(p.cur_x, 3698)
            process_queues(p)
            hud.assert_not_called()
            self.assertTrue(p.ui.contains_overlay(174))
            process_queues(p)
            hud.assert_called_once()
            self.assertFalse(p.ui.contains_overlay(174))

    def test_transfer_failure_before_move_can_retry(self):
        self.enter()
        with patch.object(self.manager, "_telejump", side_effect=OSError), self.assertLogs(level="ERROR"):
            self.move("het")
        self.assertEqual(self.raid.current_room, "nexus")
        self.assertFalse(self.owner.ui.contains_overlay(174))
        self.move("het")
        self.assertEqual(self.raid.current_room, "het")

    def test_partial_npc_deletion_retires_room_and_retries_cleanup(self):
        self.enter()
        self.move("wardens1")
        world = self.f.server.npc_world
        delete = world.delete
        count = 0

        def fail(npc):
            nonlocal count
            count += 1
            if count in (2, 3):
                raise OSError
            delete(npc)

        with patch.object(world, "delete", fail), self.assertLogs(level="ERROR"):
            self.move("tomb")
        self.assertTrue(self.manager.npcs.members(self.area.id))
        self.retired()
        self.assertFalse(world.npcs)

    def retired(self):
        self.manager.tick_reclaim(self.f.server.tick + 1)
        self.manager.destroy(self.area)
        self.ended.assert_called_once()
        self.assertFalse(self.area.occupants or self.manager.sessions or self.manager.owner_index)
        self.assertFalse(self.manager.npcs.members(self.area.id))
        self.assertFalse(self.manager._scheduled)
        self.assertFalse(list(self.area.loc_world.visual_changes()))

    def test_release_failure_during_dispatch_does_not_revive_work(self):
        self.enter()
        stale = Mock()
        self.manager.schedule(1, lambda: self.manager.destroy(self.area), session=self.area)
        self.manager.schedule(1, stale, session=self.area)
        with patch.object(self.area.loc_world, "close_private_view", side_effect=OSError), self.assertLogs(level="ERROR"):
            self.manager.tick_reclaim(self.f.server.tick + 1)
        stale.assert_not_called()
        self.retired()

    def test_partial_jump_and_failed_exit_retry_only_remaining_player(self):
        self.failed_jump()
        self.retired()
        self.assertEqual((self.owner.cur_x, self.owner.cur_z, self.owner.cur_level), self.area.spec.exit_coord)

    def test_exit_retry_does_not_recall_departed_player(self):
        self.failed_jump()
        telejump(self.owner, 3201, 3202, 0)
        self.retired()
        self.assertEqual((self.owner.cur_x, self.owner.cur_z), (3201, 3202))

    def failed_jump(self):
        self.enter()

        def fail(player, x, z, level):
            if player is self.owner:
                if inside_tombs(x, z, level):
                    telejump(player, x, z, level)
                raise OSError
            telejump(player, x, z, level)

        with patch.object(self.manager, "_telejump", fail), self.assertLogs(level="ERROR"):
            self.move("het")
        self.assertEqual((self.guest.cur_x, self.guest.cur_z, self.guest.cur_level), self.area.spec.exit_coord)

"""Cross-encounter controls for original terrain and explicit diagnostic copies."""
from unittest import TestCase
from unittest.mock import Mock, patch

from api.cheat import commands
from api.instances.instance_region import InstanceRegionManager
from api.instances.instance_settings import get_settings
from engine.game.inv import _get_inv
from engine.game.movement import telejump
from engine.process.player_build_area_processor import PlayerBuildAreaProcessor
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.world import current_world
from net.protocol_defs_r243 import ServerProt
from tests import test_kbd
from tests.test_instance_region import new_loader


class EncounterScenes(TestCase):
    def setUp(self):
        self.fixture = f = test_kbd.KingBlackDragon()
        self.addCleanup(f.doCleanups)
        f.setUp()
        loader = new_loader()
        self.regions = f.server.instance_regions = current_world().instance_regions = InstanceRegionManager(loader)
        self.build = PlayerBuildAreaProcessor(loader)

    def assert_root(self, player, expected):
        player.packet_writer.reset_mock()
        self.build.process(player)
        packets = [call.args for call in player.packet_writer.send_raw.call_args_list]
        self.assertEqual([packet for packet, _ in packets], [expected])
        if expected == ServerProt.REBUILD_NORMAL_V3:
            self.assertEqual(len(packets[0][1]), 6)
        self.build.process(player)
        self.assertEqual(player.packet_writer.send_raw.call_count, 1)

    def test_all_five_areas_coexist_without_reserving_a_slot_or_rebuilding_identity(self):
        from content.bosses.jad import instance as jad
        from content.bosses.toa import instance as toa
        from content.bosses.vorkath import instance as vorkath
        from content.bosses.zulrah import instance as zulrah

        f = self.fixture
        keys = ("kbd", jad.JadInstanceScript.key, zulrah.ZulrahInstanceScript.key,
                toa.ToaInstanceScript.key, vorkath.VorkathInstanceScript.key)
        visitors = [f.player() for _ in keys]
        for _ in range(2):
            for key, p in zip(keys, visitors):
                spec = get_settings(key)
                self.assertTrue(spec.destroy_when_empty)
                self.assertFalse(spec.spawn_on_first_join)
                self.assertTrue(spec.description)
                self.assertEqual(spec.loot_multiplier, "x1.0")
                p.build_center_x, p.build_center_z = 3200, 3200
                if key == "vorkath":
                    telejump(p, *vorkath.INSIDE_TILE, 0)
                    area = f.manager.open_area(p, key)
                else:
                    _get_inv(p)[0] = (995, 50000)
                    status, area, landing = f.manager.create(p, key, f.server.tick)
                    self.assertEqual(status, "created")
                    telejump(p, *landing)
                self.assertIs(f.manager.session_for_player(p), area)
                self.assertTrue(spec.boundary(p.cur_x, p.cur_z, p.cur_level))
                self.assertFalse(area.identity_regions)
                self.assert_root(p, ServerProt.REBUILD_NORMAL_V3)
            f.ticks(1)
            self.assertEqual(len(f.manager.sessions), 5)
            self.assertEqual(self.regions.region_count, 0)
            for p in visitors:
                area = p.private_area
                commands.cmd_instleave(p, f.server, [])
                self.assertEqual((p.cur_x, p.cur_z, p.cur_level), area.spec.exit_coord)
                self.assertTrue(area.destroyed)
                f.manager.destroy(area)
            self.assertFalse(f.manager.sessions or f.manager.owner_index)
            self.assertEqual(tuple(f.npcs.npcs.values()), (f.public,))

    def test_debug_copy_releases_on_command_and_disconnect_before_saving(self):
        f = self.fixture
        p = f.p
        origin = (p.cur_x, p.cur_z, p.cur_level)
        commands.cmd_inst(p, f.server, [])
        self.assert_root(p, ServerProt.REBUILD_REGION_V2)
        first = p._debug_instance
        commands.cmd_instfree(p, f.server, [])
        self.assert_root(p, ServerProt.REBUILD_NORMAL_V3)
        self.assertFalse(self.regions.is_active(first))
        commands.cmd_inst(p, f.server, [])
        self.assertEqual(p._debug_instance.slot, first.slot)
        saved = []
        saver = Mock()
        saver.save.side_effect = lambda s: saved.append((s.cur_x, s.cur_z, s.cur_level)) or True
        logout = PlayerLogoutProcess(f.server._players, Mock(), saving_service=saver)
        logout.save_before_relogin(p)
        self.assertEqual(self.regions.region_count, 0)
        self.assertEqual(saved, [origin])
        self.assertIsNone(p._debug_instance)

    def test_debug_cleanup_preserves_a_later_destination_and_unrelated_deck(self):
        f, p = self.fixture, self.fixture.p
        with patch.object(commands, "telejump", side_effect=RuntimeError("cancelled")):
            with self.assertRaisesRegex(RuntimeError, "cancelled"):
                commands.cmd_inst(p, f.server, [])
        self.assertEqual(self.regions.region_count, 0)
        self.assertIsNone(p._debug_instance)
        commands.cmd_inst(p, f.server, ["257", "2"])
        self.assertEqual(p.cur_level, 2)
        self.assertEqual(self.regions.zone_copy_at(p.cur_x >> 3, p.cur_z >> 3, 2), (12, 12, 2, 0))
        deck = self.regions.allocate_zoned([(0, 0, 0, 8, 8, 0, 0)], 1, 1)
        telejump(p, deck.base_x, deck.base_z, 0)
        PlayerLogoutProcess(f.server._players, Mock()).save_before_relogin(p)
        self.assertTrue(self.regions.is_active(deck))
        self.assertEqual(self.regions.region_count, 1)
        self.assertEqual((p.cur_x, p.cur_z), (deck.base_x, deck.base_z))
        self.regions.free(deck)

from collections import deque
from types import SimpleNamespace
from unittest import skipUnless
from unittest.mock import Mock, patch

from api.cheat.commands import COMMANDS
from api.combat.combat_commons.types import CombatState
from api.config.refs import interfaces
from api.instances import instance_region
from api.player_output import dialogs, ui_api
from api.player_output.interfaces import InterfaceState
from api.stats.stats import init_stats
from content.skills.construction.construction import ActiveHouse, ConstructionPlugin, FurnitureItem, House, Room
from engine.events.event_bus import EventBus
from engine.game.inv import _get_inv
from engine.game.loc_world import _zone_queue
from engine.game.player_queue import delay, process_queues
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from game_server import PlayerSession
from net import client_encoders
from net.messages import MoveGameClick
from net.player_info import PlayerInfoState
from net.protocol import encode_game_click
from tests.fixtures import MapTestCase, loaded_dumps
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


class ConstructionPackets(MapTestCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(COMMANDS))
        self.enterContext(patch.dict(dialogs.PAUSEBUTTON_HANDLERS))
        self.bus = EventBus()
        self.server = SimpleNamespace(packet_registry=PacketHandlerRegistry(), persistence_registry=Mock(),
                                      map_loader=Mock(loc_angles={}), loc_world=Mock(loc_angles={}), _players={})
        dialogs.register_dialog_packets(self.server)
        self.plugin = ConstructionPlugin()
        self.plugin.startup(self.bus, self.server)
        self.dispatcher = dispatcher = InteractionDispatcher(self.defs, None)
        dispatcher.bus = self.bus
        self.inputs = PlayerInputProcess(Mock(), dispatcher, self.bus, None, Mock(),
                                         packet_registry=self.server.packet_registry)
        store = VarbitStore()
        store.defs.update(loaded_dumps().varbit_defs)
        player = self.player = PlayerSession("builder", 1, None, None, None, Mock(), fully_ready=True,
                                             packet_writer=Mock(), player_info_state=PlayerInfoState(1))
        player.incoming_packets = deque()
        player.ui = InterfaceState(self.bus)
        player.combat = CombatState()
        player.stats = init_stats()
        player.varps = PlayerVarps(store)
        player.cur_x, player.cur_z, player.cur_level = 3215, 3212, 1
        player.build_center_x, player.build_center_z = player.cur_x, player.cur_z
        _get_inv(player)[0] = (995, 5000)
        self.room = Room("PARLOUR", 1, 1, 1, 0)
        region = SimpleNamespace(base_x=3200, base_z=3200, width_tiles=40, length_tiles=40,
                                 contains=lambda x, z: True)
        player.poh_active = ActiveHouse(player.username, House(rooms=[self.room]), region, 5, 0)
        player.poh_active.pending_load = False
        player.poh_free_build = True

    def send(self, packet):
        opcode, payload = packet
        self.player.incoming_packets.append((opcode[0], payload))
        self.inputs.process(self.player)
        self.inputs.logout_process.queue_logout.assert_not_called()

    def click(self, loc, op=5):
        self.send(client_encoders.oploc(op, loc, self.player.cur_x - 1, self.player.cur_z))
        process_interaction(self.player, Mock(), self.bus, 100)

    def pick(self, group, child, slot):
        self.send(client_encoders.resume_pause_button(group << 16 | child, slot))

    def ticks(self, count):
        for _ in range(count):
            self.bus.publish_unbound("player_tick", session=self.player)

    def test_build_progress_is_separate_from_production_timing(self):
        self.room.kind = "FORMAL_GARDEN"
        self.click(15375)
        self.pick(458, 2, 1)
        self.ticks(1)
        self.assertFalse(self.room.furniture)
        self.ticks(1)
        self.assertEqual([item.furniture for item in self.room.furniture], ["SMALL_SUNFLOWER"])
        self.assertIsNone(self.player.poh_build_task)

    def test_upgrade_requires_the_same_previous_tier(self):
        self.room.kind = "PORTAL_NEXUS"
        marble = FurnitureItem("PORTAL_NEXUS_SPACE", "MARBLE_PORTAL_NEXUS", 6, 4, 10, 0)
        self.room.furniture.append(marble)
        self.click(33408, 4)
        self.assertEqual(self.player.open_modal_ifaces, [458])
        self.pick(458, 2, 3)
        self.assertIsNone(getattr(self.player, "poh_build_task", None))
        self.click(33408, 4)
        self.room.furniture.clear()
        self.pick(458, 2, 2)
        self.assertIsNone(getattr(self.player, "poh_build_task", None))
        self.room.furniture.append(marble)
        self.click(33408, 4)
        self.pick(458, 2, 2)
        self.ticks(5)
        self.assertEqual([item.furniture for item in self.room.furniture], ["GILDED_PORTAL_NEXUS"])

    def test_stairs_recheck_the_site_before_accepting_direction(self):
        self.room.kind = "SKILL_HALL"
        self.click(15380)
        self.pick(458, 2, 1)
        self.assertIsNotNone(self.player.pending_choice_input)
        self.player.poh_active.house.rooms[:] = [Room("SKILL_HALL", 1, 1, 1, 0)]
        self.pick(219, 1, 1)
        self.assertIsNone(getattr(self.player, "poh_build_task", None))

    def test_chair_rechecks_materials_and_charges_each_swing_once(self):
        self.player.poh_free_build = False
        inv = _get_inv(self.player)
        inv[1:6] = [(2347, 1), (8794, 1), (960, 1), (960, 1), (1539, 2)]
        self.click(4515)
        inv[4] = None
        self.pick(458, 2, 1)
        self.assertIsNone(getattr(self.player, "poh_build_task", None))
        self.assertEqual(inv[5], (1539, 2))
        inv[4] = (960, 1)
        self.click(4515)
        self.pick(458, 2, 1)
        with patch("random.randrange", return_value=99):
            self.ticks(1)
            self.assertEqual(inv[5], (1539, 1))
            self.pick(458, 2, 1)
            self.ticks(1)
        self.assertEqual(inv[3:6], [None, None, None])
        self.assertEqual([item.furniture for item in self.room.furniture], ["CRUDE_WOODEN_CHAIR"])

    def test_room_requires_displayed_list_row(self):
        self.click(15305)
        self.assertEqual(self.player.open_modal_ifaces, [212])
        for child, slot in ((0, 1), (4, 0), (4, 8), (4, 10), (4, 30)):
            self.pick(212, child, slot)
            self.assertEqual(self.player.open_modal_ifaces, [212])
        self.pick(212, 4, 1)
        self.assertEqual(self.player.poh_preview["kind"], "PARLOUR")
        self.assertIsNotNone(self.player.pending_choice_input)
        self.pick(219, 1, 4)
        self.assertIsNone(getattr(self.player, "poh_preview", None))

    def test_furniture_requires_contents_and_finishes_after_menu_closes(self):
        self.click(4515)
        self.assertEqual(self.player.open_modal_ifaces, [458])
        for child, slot in ((0, 1), (2, 0), (2, 8)):
            self.pick(458, child, slot)
            self.assertEqual(self.player.open_modal_ifaces, [458])
        self.pick(458, 2, 1)
        self.assertFalse(self.player.open_modal_ifaces)
        self.assertIsNotNone(self.player.poh_build_task)
        self.ticks(10)
        self.assertEqual([item.furniture for item in self.room.furniture], ["CRUDE_WOODEN_CHAIR"])

    def test_interrupted_preview_unplaces_once_without_building(self):
        for reason in ("delay", "replacement", "logout"):
            with self.subTest(reason=reason):
                self.click(15305)
                self.pick(212, 4, 1)
                preview = self.player.poh_preview
                with patch.object(self.plugin, "_preview_unplace", wraps=self.plugin._preview_unplace) as undo:
                    if reason == "delay":
                        delay(self.player, 2)
                        self.pick(219, 1, 3)
                        delay(self.player, 0)
                    elif reason == "replacement":
                        dialogs.mesbox(self.player, "Replacement", None)
                        self.pick(219, 1, 3)
                        self.assertTrue(self.player.ui.contains_modal(229))
                        self.pick(229, 4, -1)
                    else:
                        PlayerLogoutProcess({1: self.player}, Mock()).queue_logout(self.player)
                    self.assertIsNone(self.player.poh_preview)
                    undo.assert_called_once_with(self.player.poh_active, preview, self.player)
                self.assertEqual(self.player.poh_active.house.rooms, [self.room])
                self.assertEqual(_get_inv(self.player)[0], (995, 5000))

    def test_walk_dismisses_room_preview(self):
        self.click(15305)
        self.pick(212, 4, 1)
        self.assertIsNotNone(self.player.poh_preview)
        self.send(encode_game_click(MoveGameClick(3214, 3212, 0)))
        self.assertIsNone(getattr(self.player, "poh_preview", None))
        self.pick(219, 1, 3)
        self.assertEqual(self.player.poh_active.house.rooms, [self.room])

    @skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_build_rotate_pay_and_recompose_from_cached_garden(self):
        self.addCleanup(_zone_queue.clear_pending)
        self.server.loc_world = self.dispatcher.loc_world = self.world
        self.server.map_loader = self.map_loader
        regions = instance_region.InstanceRegionManager(self.map_loader)
        self.enterContext(patch.object(instance_region, "_manager", regions))
        player = self.player
        player.poh_active = None
        player.poh_house = House()
        self.assertTrue(self.plugin.enter_house(player, True))
        active = player.poh_active
        self.bus.publish_unbound("map_build_complete", session=player)
        x, z = active.region.base_x + 23, active.region.base_z + 19
        self.assertEqual(self.world.live_loc_is(x, z, 1, 15313), (0, 2))
        player.cur_x, player.cur_z = x, z + 1
        player.build_center_x, player.build_center_z = x, z
        self.send(client_encoders.oploc(5, 15313, x, z))
        process_interaction(player, self.map_loader, self.bus, 100)
        self.assertEqual(player.open_modal_ifaces, [212])
        self.pick(212, 4, 1)
        self.assertTrue(player.poh_preview["placed_keys"])
        self.pick(219, 1, 1)
        self.assertEqual(player.poh_preview["rot"], 1)
        self.pick(219, 1, 3)
        self.pick(219, 1, 3)
        room = player.poh_house.room_at(5, 4, 1)
        self.assertEqual((room.kind, room.rot), ("PARLOUR", 1))
        self.assertIsNot(player.poh_active, active)
        self.assertEqual(regions.region_count, 1)
        self.assertEqual(_get_inv(player)[0], (995, 4000))
        self.assertTrue(any(tile[2] == 4515 for tile in self.plugin._room_tiles(player.poh_active, room)))

    def test_reopening_and_replacing_menus_discard_previous_rows(self):
        self.click(4515)
        self.click(29140)
        self.pick(458, 2, 4)
        self.assertEqual(self.player.open_modal_ifaces, [458])
        self.click(15305)
        self.pick(458, 2, 1)
        self.assertEqual(self.player.open_modal_ifaces, [212])
        self.assertIsNone(getattr(self.player, "poh_build_task", None))
        self.click(4516)
        self.pick(212, 4, 1)
        self.assertEqual(self.player.open_modal_ifaces, [458])
        self.pick(458, 2, 1)
        self.ticks(10)
        self.assertEqual([item.space for item in self.room.furniture], ["CHAIR_SPACE2"])

    def test_delayed_selection_leaves_floating_modal_and_chat_open(self):
        self.click(15305)
        ui_api.if_open_floater(self.player, interfaces.all_settings, modal=True)
        callback = Mock()
        dialogs.mesbox(self.player, "Still here", callback)
        delay(self.player, 2)
        self.pick(212, 4, 1)
        self.assertFalse(self.player.open_modal_ifaces)
        self.assertTrue(self.player.ui.contains_modal(interfaces.all_settings))
        self.assertTrue(self.player.ui.contains_modal(229))
        delay(self.player, 0)
        self.pick(229, 4, -1)
        callback.assert_called_once_with()

    def test_delayed_selection_consumes_menu_without_building_or_replay(self):
        self.player.poh_free_build = False
        _get_inv(self.player)[1:6] = [(2347, 1), (8794, 1), (960, 1), (960, 1), (1539, 2)]
        for loc, group, child in ((15305, 212, 4), (4515, 458, 2)):
            with self.subTest(group=group):
                self.click(loc)
                before = _get_inv(self.player)[:]
                delay(self.player, 2)
                self.pick(group, child, 1)
                self.assertFalse(self.player.open_modal_ifaces)
                self.assertIsNone(self.player.main_modal_data)
                self.assertNotIn(group, self.player.ui.events)
                self.assertEqual(self.player._delay_ticks, 2)
                process_queues(self.player)
                process_queues(self.player)
                self.pick(group, child, 1)
                self.ticks(10)
                self.assertIsNone(getattr(self.player, "poh_preview", None))
                self.assertIsNone(getattr(self.player, "poh_build_task", None))
                self.assertFalse(self.room.furniture)
                self.assertEqual(_get_inv(self.player)[:], before)

    def test_delayed_invalid_or_revoked_selection_preserves_current_menu(self):
        for loc, group, child, previous in ((15305, 212, 4, (458, 2)), (4515, 458, 2, (212, 4))):
            with self.subTest(group=group):
                self.click(loc)
                menu = self.player.main_modal_data
                delay(self.player, 2)
                self.pick(*previous, 1)
                self.pick(group, 0, 1)
                self.pick(group, child, 0)
                self.assertIs(self.player.main_modal_data, menu)
                self.player.ui.clear_events(group)
                self.pick(group, child, 1)
                self.assertIs(self.player.main_modal_data, menu)
                self.assertEqual(self.player.open_modal_ifaces, [group])
                delay(self.player, 0)
                self.send(client_encoders.close_modal())
                self.assertIsNone(self.player.main_modal_data)

    def test_walk_and_house_release_reject_late_selections(self):
        self.click(15305)
        self.send(encode_game_click(MoveGameClick(3214, 3212, 0)))
        self.pick(212, 4, 1)
        self.assertIsNone(self.player.main_modal_data)
        self.assertIsNone(getattr(self.player, "poh_preview", None))
        self.click(4515)
        self.assertEqual(self.player.open_modal_ifaces, [458])
        self.plugin._release_house(self.player, self.player.poh_active)
        self.pick(458, 2, 1)
        self.assertFalse(self.player.open_modal_ifaces)
        self.assertIsNone(self.player.main_modal_data)
        self.assertIsNone(self.player.poh_build_task)

    def test_logout_discards_selection(self):
        self.click(4515)
        PlayerLogoutProcess({1: self.player}, Mock()).queue_logout(self.player)
        self.assertIsNone(self.player.main_modal_data)
        self.assertFalse(self.player.ui.events)
        self.pick(458, 2, 1)
        self.assertIsNone(getattr(self.player, "poh_build_task", None))

    def test_changed_house_or_build_mode_cannot_consume_materials(self):
        self.click(15305)
        active = self.player.poh_active
        self.player.poh_active = ActiveHouse(active.owner, active.house, active.region, 5, 0)
        self.pick(212, 4, 1)
        self.assertIsNone(getattr(self.player, "poh_preview", None))
        self.player.poh_active = active
        self.click(4515)
        active.house.build_mode = False
        self.pick(458, 2, 1)
        self.assertIsNone(getattr(self.player, "poh_build_task", None))
        active.house.build_mode = True
        self.click(4515)
        self.pick(458, 2, 1)
        self.assertIsNotNone(self.player.poh_build_task)
        active.house.rooms.clear()
        self.bus.publish_unbound("player_tick", session=self.player)
        self.assertIsNone(self.player.poh_build_task)
        self.assertFalse(self.room.furniture)

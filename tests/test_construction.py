from engine.world import current_world
import asyncio
import gc
import weakref
from collections import deque
from types import SimpleNamespace
from unittest import skipUnless
from unittest.mock import Mock, patch

from api.cheat.commands import COMMANDS, dispatch
from api.combat.combat_commons.types import CombatState
from api.config.refs import interfaces
from api.instances import instance_region
from api.player_output import dialogs, ui_api
from api.player_output.interfaces import InterfaceState
from api.stats.stats import STAT_CONSTRUCTION, init_stats
from content.skills.construction.construction import ActiveHouse, ConstructionPlugin, FurnitureItem, House, Room
from engine.events.event_bus import EventBus
from engine.game.inv import _get_inv
from engine.game.player_queue import delay, process_queues
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from engine.process.player_main_process import PlayerMainProcess
from engine.process.player_route_request_process import PlayerRouteRequestProcess
from net.player_session import PlayerSession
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
        self.bus = EventBus()
        self.server = SimpleNamespace(packet_registry=PacketHandlerRegistry(), persistence_registry=Mock(),
                                      map_loader=Mock(loc_angles={}), loc_world=Mock(loc_angles={}), _players={})
        dialogs.register_dialog_packets(self.bus, self.server.packet_registry)
        self.climb_up = Mock()
        self.climb_down = Mock()
        self.bus.subscribe("loc_op1", 13497, self.climb_up)
        self.bus.subscribe("loc_op3", 13503, self.climb_down)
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

    def test_house_command_does_not_pin_or_switch_worlds(self):
        other = SimpleNamespace(persistence_registry=Mock())
        plugin = ConstructionPlugin()
        plugin.startup(EventBus(), other)
        with patch.object(self.plugin, "enter_house") as enter:
            dispatch(self.player, self.server, "poh build")
            enter.assert_called_once_with(self.player, True)
        last = weakref.ref(plugin)
        del plugin, other
        gc.collect()
        self.assertIsNone(last())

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

    def test_big_tree_keyboard_released_once_on_each_exit(self):
        self.room.kind = "GARDEN"
        player = self.player
        for action in ("close", "walk", "replace", "leave", "select"):
            with self.subTest(action=action):
                active = player.poh_active
                self.click(15362)
                self.assertEqual(player.ui.keyboard_owners, {458})
                self.pick(458, 2, 0)  # Invalid option must leave the menu in control.
                self.assertEqual(player.open_modal_ifaces, [458])
                player.packet_writer.reset_mock()
                if action == "close":
                    self.send(client_encoders.close_modal())
                elif action == "walk":
                    self.send(encode_game_click(MoveGameClick(3214, 3212, 0)))
                elif action == "replace":
                    ui_api.if_open_main_modal(player, 212)
                elif action == "leave":
                    self.plugin._release_house(player, active)
                    player.poh_active = active
                else:
                    self.pick(458, 2, 1)
                self.assertFalse(player.ui.keyboard_owners)
                self.send(client_encoders.close_modal())
                output = [c.kwargs["context"] for c in player.packet_writer.send_raw.call_args_list]
                self.assertEqual(output.count("CS2_2158"), 1)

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
        self.assertTrue(self.player.ui.contains_modal(219))
        self.player.poh_active.house.rooms[:] = [Room("SKILL_HALL", 1, 1, 1, 0)]
        self.pick(219, 1, 1)
        self.assertIsNone(getattr(self.player, "poh_build_task", None))

    def prepare_stairs(self):
        self.room.kind = "SKILL_HALL"
        self.room.rot = 2
        self.player.stats[STAT_CONSTRUCTION][0] = 70
        _get_inv(self.player)[0] = (995, 50000)

    def open_stairs(self, loc=13497, op=1):
        self.prepare_stairs()
        self.click(loc, op)
        self.assertTrue(self.player.ui.contains_modal(229))
        self.pick(229, 4, -1)
        self.assertTrue(self.player.ui.contains_modal(219))

    def test_occupied_stairs_use_the_registered_climb_without_a_build_prompt(self):
        house = self.player.poh_active.house
        house.rooms.extend([Room("SKILL_HALL", 1, 1, level, 0) for level in (0, 2)])
        house.build_mode = False
        self.click(13497, 1)
        self.climb_up.assert_called_once()
        self.click(13503, 1)
        self.pick(219, 1, 2)
        self.climb_down.assert_called_once()
        self.assertIsNone(self.player.pending_chat)
        self.click(4529, 1)
        self.assertEqual(self.player.cur_level, 0)
        self.assertEqual(_get_inv(self.player)[0], (995, 5000))

    def test_removed_stair_placement_invalidates_room_selection(self):
        present = Mock(return_value=True)
        with patch.object(self.dispatcher, "_loc_presence_check", return_value=present):
            self.open_stairs()
            present.return_value = False
            self.pick(219, 1, 1)
        self.assertEqual(self.player.poh_active.house.rooms, [self.room])
        self.assertEqual(_get_inv(self.player)[0], (995, 50000))

    def test_empty_stairs_reject_replaced_source_room(self):
        self.open_stairs()
        house = self.player.poh_active.house
        replacement = Room("SKILL_HALL", 1, 1, 1, 2)
        house.rooms[:] = [replacement]
        with patch("content.skills.construction.construction.if_set_text") as update, \
                patch.object(self.plugin, "enter_house") as enter:
            self.pick(219, 1, 1)
        self.assertEqual(_get_inv(self.player)[0], (995, 50000))
        self.assertEqual(house.rooms, [replacement])
        update.assert_not_called()
        enter.assert_not_called()

    def test_empty_stairs_require_current_site_level_and_payment(self):
        active = self.player.poh_active
        house = active.house
        for reason in ("active", "house", "owner", "mode", "destination", "level", "coins", "floor"):
            with self.subTest(reason=reason):
                self.open_stairs(13498)
                if reason == "active":
                    self.player.poh_active = ActiveHouse(active.owner, house, active.region, 5, 0)
                elif reason == "house":
                    active.house = House(rooms=[self.room])
                elif reason == "owner":
                    active.owner = "Visitor"
                elif reason == "mode":
                    house.build_mode = False
                elif reason == "destination":
                    house.rooms.append(Room("QUEST_HALL", 1, 1, 0, 0))
                elif reason == "level":
                    self.player.stats[STAT_CONSTRUCTION][0] = 24
                elif reason == "coins":
                    _get_inv(self.player)[0] = (995, 14999)
                else:
                    self.player.cur_level = 2
                balance = _get_inv(self.player)[0]
                rooms = list(house.rooms)
                with patch.object(self.plugin, "enter_house") as enter:
                    self.pick(219, 1, 1)
                enter.assert_not_called()
                self.assertEqual(_get_inv(self.player)[0], balance)
                self.assertEqual(house.rooms, rooms)
                self.assertIsNone(self.player.pending_chat)
                self.player.poh_active = active
                active.house = house
                active.owner = self.player.username
                house.build_mode = True
                house.rooms[:] = [self.room]
                self.player.cur_level = 1

    def test_spiral_and_message_revalidate_before_next_prompt(self):
        self.click(13503, 1)
        self.assertTrue(self.player.ui.contains_modal(219))
        active = self.player.poh_active
        active.house.rooms.clear()
        self.pick(219, 1, 1)
        self.assertIsNone(self.player.pending_chat)
        active.house.rooms.append(self.room)
        self.click(13503, 1)
        self.pick(219, 1, 2)
        self.assertTrue(self.player.ui.contains_modal(229))
        active.house.build_mode = False
        self.pick(229, 4, -1)
        self.assertIsNone(self.player.pending_chat)

    def test_empty_stairs_interruptions_and_late_replies(self):
        for reason in ("cancel", "walk", "replace", "delay", "logout"):
            with self.subTest(reason=reason):
                self.open_stairs()
                if reason == "cancel":
                    self.pick(219, 1, 3)
                elif reason == "walk":
                    self.send(encode_game_click(MoveGameClick(3214, 3212, 0)))
                elif reason == "replace":
                    dialogs.mesbox(self.player, "Replacement", None)
                elif reason == "delay":
                    delay(self.player, 1)
                    self.pick(219, 1, 1)
                    delay(self.player, 0)
                else:
                    PlayerLogoutProcess({1: self.player}, Mock()).queue_logout(self.player)
                self.pick(219, 1, 1)
                if reason == "replace":
                    self.assertTrue(self.player.ui.contains_modal(229))
                    self.pick(229, 4, -1)
                self.assertIsNone(self.player.pending_chat)
                self.assertEqual(_get_inv(self.player)[0], (995, 50000))
                self.assertEqual(self.player.poh_active.house.rooms, [self.room])

    def approach_stairs(self, distance=2):
        self.prepare_stairs()
        self.dispatcher.loc_world = self.world
        player = self.player
        player.cur_x, player.cur_z = 3212, 3212 - distance
        player._collision_ref = self.map_loader.collision
        for z in range(3210, 3214):
            player._collision_ref.set(3212, z, 1, 0)
        self.world.loc_add(3212, 3212, 1, 13497, 10, 0)
        self.send(client_encoders.oploc(1, 13497, 3212, 3212))

    def main_tick(self, tick):
        PlayerRouteRequestProcess(self.map_loader, self.inputs.logout_process).process([self.player])
        main = PlayerMainProcess(self.bus, Mock(), self.map_loader, Mock())
        asyncio.run(main.process(self.player, tick))
        self.inputs.process(self.player)
        self.inputs.logout_process.queue_logout.assert_not_called()

    @skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_delayed_stair_arrival_waits_for_access_before_prompt_and_payment(self):
        self.approach_stairs()
        player = self.player
        self.assertIsNotNone(player.interaction)
        delay(player, 3)
        self.main_tick(100)
        self.assertEqual((player.cur_x, player.cur_z), (3212, 3211))
        self.assertFalse(player.ui.contains_modal(229))
        self.main_tick(101)
        self.assertFalse(player.ui.contains_modal(229))
        self.assertIsNotNone(player.interaction)
        self.main_tick(102)
        self.assertTrue(player.ui.contains_modal(229))
        self.assertIsNone(player.interaction)
        self.pick(229, 4, -1)
        self.main_tick(103)
        self.assertTrue(player.ui.contains_modal(219))
        with patch.object(self.plugin, "enter_house") as enter:
            self.pick(219, 1, 1)
            self.pick(219, 1, 1)
        enter.assert_called_once()
        self.assertEqual(_get_inv(player)[0], (995, 35000))
        self.assertEqual(player.poh_active.house.room_at(1, 1, 2).kind, "SKILL_HALL")

    @skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_stair_replacement_during_delay_rejects_late_replies(self):
        self.approach_stairs()
        delay(self.player, 3)
        self.main_tick(100)
        self.world.loc_add(3212, 3212, 1, 13497, 10, 1)
        self.main_tick(101)
        self.assertIsNotNone(self.player.interaction)
        self.main_tick(102)
        self.assertIsNone(self.player.interaction)
        self.assertFalse(self.player.ui.contains_modal(229))
        self.pick(229, 4, -1)
        self.pick(219, 1, 1)
        self.assertEqual(_get_inv(self.player)[0], (995, 50000))
        self.assertEqual(self.player.poh_active.house.rooms, [self.room])

    @skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_logout_discards_delayed_stair_request_and_route(self):
        self.approach_stairs()
        self.assertIsNotNone(self.player.interaction)
        delay(self.player, 3)
        PlayerLogoutProcess({1: self.player}, Mock()).queue_logout(self.player)
        self.assertIsNone(self.player.interaction)
        self.assertEqual(self.player.target_x, -1)
        self.assertFalse(self.player.client_route_requested)

    @skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_adjacent_stair_click_during_delay_requires_a_new_click(self):
        delay(self.player, 1)
        self.approach_stairs(distance=1)
        self.assertIsNone(self.player.interaction)
        self.main_tick(100)
        self.assertFalse(self.player.ui.contains_modal(229))
        self.send(client_encoders.oploc(1, 13497, 3212, 3212))
        self.main_tick(101)
        self.assertTrue(self.player.ui.contains_modal(229))

    def test_stairs_charge_once_preserve_rotation_and_connect_the_destination_hall(self):
        house = self.player.poh_active.house
        self.room.furniture.append(FurnitureItem("SKILL_HALL_STAIRCASE", "OAK_STAIRCASE", 3, 4, 10, 1))
        for loc, op, pick, plane, kind, cost in (
            (13497, 1, 2, 2, "QUEST_HALL_DS", 25000),
            (13498, 1, 1, 0, "SKILL_HALL", 15000),
            (4529, 1, 3, 0, "DUNGEON_STAIRS_ROOM", 7500),
            (13503, 2, 1, 2, "SKILL_HALL_DS", 15000),
            (13503, 3, 2, 0, "QUEST_HALL", 25000),
        ):
            with self.subTest(loc=loc, op=op):
                self.open_stairs(loc, op)
                with patch.object(self.plugin, "enter_house") as enter:
                    self.pick(219, 1, pick)
                    self.pick(219, 1, pick)
                enter.assert_called_once_with(self.player, True, spawn=(1, 1, 7, 4, 1))
                self.assertEqual(_get_inv(self.player)[0], (995, 50000 - cost))
                room = house.room_at(1, 1, plane)
                self.assertEqual((room.kind, room.rot), (kind, 2))
                if plane == 2:
                    upper, = room.furniture
                    self.assertEqual(upper.space, kind.removesuffix("_DS") + "_STAIRCASE_DS")
                    self.assertEqual((upper.furniture, upper.x, upper.z, upper.rot), ("OAK_STAIRCASE_DS", 3, 4, 1))
                house.rooms.remove(room)

    def test_building_stairs_into_existing_quest_hall_uses_its_upper_hotspot(self):
        self.room.kind = "SKILL_HALL"
        upper = Room("QUEST_HALL", 1, 1, 2, 0)
        self.player.poh_active.house.rooms.append(upper)
        self.click(15380)
        self.pick(458, 2, 1)
        self.pick(219, 1, 1)
        with patch.object(self.plugin, "enter_house") as enter:
            self.ticks(10)
        enter.assert_called_once()
        self.assertEqual(upper.kind, "QUEST_HALL_DS")
        self.assertEqual(upper.furniture[0].space, "QUEST_HALL_STAIRCASE_DS")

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
        self.assertTrue(self.player.ui.contains_modal(219))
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

    def cached_house(self):
        from engine.process.player_zone_update_processor import PlayerZoneUpdateProcessor

        self.server.zone_processor = PlayerZoneUpdateProcessor(self.world)
        self.server.tick = 1
        self.addCleanup(current_world().zone_updates.clear_pending)
        self.server.loc_world = self.dispatcher.loc_world = self.world
        self.server.map_loader = self.map_loader
        regions = instance_region.InstanceRegionManager(self.map_loader)
        regions.loc_world = self.world
        self.enterContext(patch.object(current_world(), "instance_regions", regions))
        self.player.poh_active = None
        return regions

    @skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_house_palette_is_pinned_and_previews_never_publish_collision(self):
        from engine.process.player_build_area_processor import PlayerBuildAreaProcessor
        from engine.routefinder.collision_flags import BLOCK_WALK
        from net.rebuild_r243 import npc_build_base

        regions = self.cached_house()
        build = PlayerBuildAreaProcessor(self.map_loader)
        p = self.player
        p.browser_client = True
        p.stats[STAT_CONSTRUCTION][0] = 75
        p.poh_house = House(style=0, rooms=[Room("PARLOUR", 5, 5, 1, 3)])
        self.assertTrue(self.plugin.enter_house(p, True))
        active = p.poh_active
        region = active.region
        base = region.base_x, region.base_z
        self.plugin._house_tick(p)
        self.assertTrue(active.pending_load)

        def rebuilds():
            p.packet_writer.reset_mock()
            build.process(p)
            return [c.args[1] for c in p.packet_writer.send_raw.call_args_list
                    if c.kwargs.get("context") == "REBUILD_REGION_DYNAMIC"]

        packet, = rebuilds()
        self.assertEqual(npc_build_base(packet, instanced=True), base)
        self.assertEqual((p.build_center_x, p.build_center_z), (base[0] + 52, base[1] + 52))
        self.plugin._house_tick(p)
        self.assertFalse(active.pending_load)
        x, z = active.yard_x, active.yard_z
        self.assertEqual((x, z), (base[0] + 16, base[1] + 16))
        self.assertEqual(regions.zone_copy_at((x >> 3) - 1, z >> 3, 2), (236, 881, 0, 0))
        collision = self.map_loader.collision
        self.assertTrue(collision.get_static(x - 1, z, 2) & BLOCK_WALK)
        self.assertEqual(regions.zone_copy_at((x >> 3) + 5, (z >> 3) + 5, 2)[3], 3)
        self.assertIsNone(regions.zone_copy_at(base[0] >> 3, base[1] >> 3, 0))

        for plane in (0, 1, 2):
            p.cur_x, p.cur_z, p.cur_level = x, z, plane
            def snapshot():
                return (regions.zone_copy_at(x >> 3, z >> 3, plane),
                        [collision.get_static(x + i, z + j, plane) for i in range(8) for j in range(8)])
            before = snapshot()
            for rot in range(4):
                preview = dict(kind="PARLOUR", gx=0, gz=0, plane=plane, rot=rot, placed_keys=[])
                self.plugin._preview_place(active, preview, p)
                self.assertTrue(preview["placed_keys"])
                if plane == 0:
                    self.assertEqual(preview["filler_zone"], (x >> 3, z >> 3, 0))
                self.assertEqual(snapshot(), before)
                self.assertEqual(rebuilds(), [])
                self.plugin._preview_unplace(active, preview, p)
                self.assertFalse(preview["placed_keys"])
                self.assertNotIn("filler_zone", preview)
                resets = [c for c in p.packet_writer.send_raw.call_args_list
                          if c.kwargs.get("context", "").startswith("ZONE_RESET")]
                self.assertEqual(len(resets), int(plane == 0))
                self.assertEqual(snapshot(), before)
                self.assertEqual(rebuilds(), [])

        p.cur_level = 0
        self.plugin._commit_room(p, active, Room("PARLOUR", 0, 0, 0, 2))
        self.assertFalse(regions.is_active(region))
        self.assertEqual(len(rebuilds()), 1)
        self.assertEqual(rebuilds(), [])
        active = p.poh_active
        x, z = active.yard_x, active.yard_z
        self.assertEqual(regions.zone_copy_at(x >> 3, z >> 3, 0)[3], 2)
        self.assertTrue(collision.is_zone_allocated(x, z, 0))
        self.plugin.leave_house(p)
        self.assertIsNone(regions.zone_copy_at(x >> 3, z >> 3, 0))
        self.assertFalse(collision.is_zone_allocated(x, z, 0))

    @skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_door_options_refresh_hinges_without_reopening_the_house(self):
        from engine.process.player_build_area_processor import PlayerBuildAreaProcessor

        self.cached_house()
        p = self.player
        p.poh_house = House(rooms=[Room("PARLOUR", 4, 4, 1, 2), Room("PARLOUR", 4, 5, 1, 0)])
        self.assertTrue(self.plugin.enter_house(p, False))
        active = p.poh_active
        build = PlayerBuildAreaProcessor(self.map_loader)
        build.process(p)
        self.plugin._on_map_built(p)
        initial = p.cur_x, p.cur_z, p.cur_level
        self.assertTrue(active.door_sites)
        x, z, level = next(iter(active.door_sites))
        self.plugin._poh_door_click(p, {"x": x, "z": z}, None)
        for mode in (2, 1, 0):
            p.packet_writer.reset_mock()
            self.plugin._set_doors_option(p, active, mode)
            build.process(p)
            self.assertIs(p.poh_active, active)
            self.assertEqual((p.cur_x, p.cur_z, p.cur_level), initial)
            self.assertFalse(any("REBUILD" in c.kwargs.get("context", "")
                                 for c in p.packet_writer.send_raw.call_args_list))
            for (tx, tz, plane), (shape, angle, side) in active.door_sites.items():
                dx = (tx & 7 == 7) - (tx & 7 == 0)
                dz = (tz & 7 == 7) - (tz & 7 == 0)
                for opened in (0, 1):
                    pos = tx + opened * dx, tz + opened * dz, plane
                    live = [i for i, _, _ in self.world.dynamic_locs_at(*pos) if 13100 <= i <= 13103]
                    self.assertEqual(live, [13100 + side + 2 * opened] if mode == opened else [])
        self.plugin.leave_house(p)

    def test_second_style_bank_selects_blocked_ring_and_rotated_upstairs_roof(self):
        house = House(style=5, rooms=[Room("BEDROOM", 4, 4, 2, 3)])
        palette = {(x, z, p): source for x, z, p, *source in self.plugin._build_placements(house, 5, 2)}
        self.assertEqual(palette[3, 3, 2], [244, 881, 1, 0])
        self.assertEqual(palette[6, 6, 2], [246, 887, 1, 3])
        self.assertEqual(palette[6, 6, 3], [241, 882, 1, 3])

    def test_friend_portal_does_not_take_over_another_house(self):
        self.player.poh_active = None
        with patch("content.skills.construction.construction.mes") as message:
            self.plugin._portal_friend(self.player)
        self.assertIn("not available", message.call_args.args[1])
        self.assertIsNone(self.player.poh_active)

    @skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_cached_stairs_recompose_both_halls_on_the_same_tile(self):
        regions = self.cached_house()
        player = self.player
        player.stats[STAT_CONSTRUCTION][0] = 70
        _get_inv(player)[0] = (995, 50000)
        stair = FurnitureItem("SKILL_HALL_STAIRCASE", "OAK_STAIRCASE", 3, 4, 10, 1)
        room = Room("SKILL_HALL", 5, 5, 1, 2, [stair])
        player.poh_house = House(rooms=[room])
        self.assertTrue(self.plugin.enter_house(player, True))
        active = player.poh_active
        self.bus.publish_unbound("map_build_complete", session=player)
        x, z, _, shape, angle = next(tile for tile in self.plugin._room_tiles(active, room) if tile[2] == 13497)
        player.cur_x, player.cur_z = x - 1, z
        player.build_center_x, player.build_center_z = x, z
        self.send(client_encoders.oploc(1, 13497, x, z))
        process_interaction(player, self.map_loader, self.bus, 100)
        self.pick(229, 4, -1)
        self.pick(219, 1, 2)
        self.pick(219, 1, 2)
        self.assertIsNot(active, player.poh_active)
        self.assertEqual(regions.region_count, 1)
        self.assertEqual(_get_inv(player)[0], (995, 25000))
        upper = player.poh_house.room_at(5, 5, 2)
        self.assertEqual((upper.kind, upper.rot), ("QUEST_HALL_DS", 2))
        self.assertEqual(self.world.live_loc_is(x, z, 2, 13498), (shape, angle))

    @skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_build_rotate_pay_and_recompose_from_cached_garden(self):
        regions = self.cached_house()
        player = self.player
        player.poh_house = House()
        self.assertTrue(self.plugin.enter_house(player, True))
        active = player.poh_active
        self.bus.publish_unbound("map_build_complete", session=player)
        x, z = active.region.base_x + 55, active.region.base_z + 51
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

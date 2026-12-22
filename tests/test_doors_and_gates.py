"""Revision 243 door operations through the packet dispatcher and world tick."""

from engine.world import current_world
import asyncio
from collections import deque
from copy import deepcopy
from hashlib import sha256
import json
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from api.instances import instance_region
from api.locs.door_catalog import DoorCatalog
from api.locs.door_state import Loc
from api.parsers.multiloc_builder import build_multiloc_table
from api.player_output.dialogs import mesbox, register_dialog_packets
from api.player_output.ui_api import has_chat_dialog
from api.player_output.interfaces import InterfaceState
from api.parsers import sym_resolve
from api.stats.stats import STAT_CRAFTING, init_stats
from content.skills.construction.construction import House, IF_LOADING
from content.generic.locs.al_kharid_gate import CLOSED as AL_KHARID
from content.generic.locs.door_data import DOOR_DATA, DOOR_NAMES
from content.generic.locs.door_mechanics import DoorMechanics, VARROCK_CLOSED, VARROCK_OPEN
from engine.events.event_bus import EventBus
from engine.events.plugin_scan import PluginScan
from engine.game.inv import INV_INVENTORY, INV_WORN, get_inv, inv_count
from engine.game.loc_world import LocWorld
from engine.game.player_queue import delay, process_queues
from engine.game.step_validator import can_travel
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_zone_update_processor import PlayerZoneUpdateProcessor
from engine.routefinder.collision_map import CollisionFlagMap
from engine.routefinder.reach_strategy import reached
from net import client_encoders, interface_output
from net.crypto import IsaacRandom
from net.messages import MoveGameClick
from net.protocol import encode_game_click
from net.native_client_r243 import NativeClientR243
from net.packet_framing import JagBuf, PacketReader
from net.protocol_defs_r243 import ClientProt
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE
from tests.fixtures import MapTestCase, loaded_dumps


METAL_GATE = (Loc(1727, 2816, 3182, 0, 0, 0), Loc(1728, 2816, 3183, 0, 0, 0))
REVERSED_METAL_GATE = (Loc(1728, 2933, 3320, 0, 0, 3), Loc(1727, 2934, 3320, 0, 0, 3))
WOODEN_GATE = (Loc(12986, 3188, 3279, 0, 0, 1), Loc(12987, 3189, 3279, 0, 0, 1))
PALACE_DOOR = Loc(32464, 3222, 3479, 0, 0, 3)
GUILD_DOOR = Loc(14910, 2933, 3289, 0, 0, 3)
RELEASE_GATE = (Loc(60763, 3262, 3294, 0, 0, 1), Loc(60760, 3263, 3294, 0, 0, 1))
LOCKED_DOOR = Loc(9563, 3012, 3189, 0, 0, 2)


class DoorAndGateTests(MapTestCase):
    def setUp(self):
        super().setUp()
        self.bus = EventBus()
        self.messages = self.enterContext(patch("api.player_output.ui_api._message"))
        self.dispatcher = InteractionDispatcher(self.defs, None, players={})
        self.dispatcher.bus = self.bus
        if self.cache:
            self.dispatcher._multiloc_table = build_multiloc_table(self.world.loc_types)
        else:
            palace_locs = {
                loc_id: {"name": self.defs.locs[loc_id].name, "models": ((15236,),),
                         "ops": self.defs.locs[loc_id].ops,
                         "width": 1, "length": 1, "block_walk": 2, "block_range": True,
                         "break_route_finding": False}
                for loc_id in (PALACE_DOOR.id, PALACE_DOOR.id + 1)
            }
            self.world = LocWorld(CollisionFlagMap(), palace_locs)
            self.map_loader = SimpleNamespace(collision=self.world.collision, find_path=Mock(return_value=[]))
            self.dispatcher._multiloc_table = {
                loc.id: ("varp", 273, {0: 44052 + index}, 44050 + index)
                for index, loc in enumerate(AL_KHARID)
            }
        self.dispatcher.loc_world = self.world
        self.server = SimpleNamespace(loc_world=self.world, entity_defs=self.defs,
                                      dumps_loader=loaded_dumps(),
                                      map_loader=self.map_loader, combat_system=Mock(),
                                      persistence_registry=Mock(), _players={})

        self.server.packet_registry = PacketHandlerRegistry()
        register_dialog_packets(self.bus, self.server.packet_registry)
        self.inputs = PlayerInputProcess({}, self.dispatcher, self.bus, None, Mock(),
                                         packet_registry=self.server.packet_registry)

        def create_doors(*args, **kwargs):
            self.doors = DoorMechanics(*args, **kwargs)
            return self.doors

        with patch("content.generic.locs.doors.DoorMechanics", create_doors):
            PluginScan("content.generic.locs").start(self.bus, self.server)
        self.world.begin_cycle(10)
        current_world().zone_updates.clear_pending()
        self.addCleanup(current_world().zone_updates.clear_pending)
        for target in (
            "content.generic.locs.door_mechanics._send_synth_sound",
            "content.generic.locs.al_kharid_gate._send_synth_sound",
            "content.generic.locs.locked_doors._send_synth_sound",
            "content.generic.locs.al_kharid_gate.inv_send",
        ):
            self.enterContext(patch(target))

    def start_skills(self):
        self.enterContext(patch("api.skills.production_task._TASK_ATTRS", []))
        with (patch.object(sym_resolve, "_loader", None),
              patch("content.skills.construction.construction._register_commands")):
            sym_resolve.init_resolver(self.server.dumps_loader)
            PluginScan(("content.skills.construction", "content.skills.crafting")).start(
                self.bus, self.server)

    def place_cached(self, *locs):
        for loc in locs:
            if self.cache:
                for x in (loc.x - 2, loc.x, loc.x + 2):
                    for z in (loc.z - 2, loc.z, loc.z + 2):
                        self.map_loader.load_square(x >> 6, z >> 6)
                self.assertEqual(self.world.live_loc_is(loc.x, loc.z, loc.level, loc.id),
                                 (loc.shape, loc.angle), loc)
            else:
                for dx in range(-3, 4):
                    for dz in range(-3, 4):
                        x, z = loc.x + dx, loc.z + dz
                        if not self.world.collision.is_zone_allocated(x, z, loc.level):
                            self.world.collision.set(x, z, loc.level, 0)
                self.world.loc_angles[loc.x, loc.z, loc.level, loc.id] = loc.shape, loc.angle
                self.world.loc_add(loc.x, loc.z, loc.level, loc.id, loc.shape, loc.angle)

    def player(self, x, z, *, stage=0):
        varps = Mock()
        varps.get_varp.return_value = stage
        varps.flush_changed.return_value = ()
        return SimpleNamespace(username="tester", cur_x=x, cur_z=z, prev_x=x, prev_z=z, cur_level=0,
                               ui=InterfaceState(), writer=Mock(), packet_writer=Mock(),
                               varps=varps, invs={}, player_info_state=Mock(active_face_entity=None),
                               running=False, target_x=-1, target_z=-1, interaction=None,
                               _collision_ref=self.world.collision)

    def click(self, session, loc, op=1, *, visible_id=None, operate=True):
        session.prev_x, session.prev_z = session.cur_x, session.cur_z
        loc_id = loc.id if visible_id is None else visible_id
        buf = JagBuf(capacity=8)
        if op == 1:
            prot = ClientProt.OPLOC1_V2
            buf.p2(loc.x)
            buf.p2(loc.z)
            buf.p2_alt3(loc_id)
            buf.p1_alt2(0)
            buf.p1_alt2(0)
        elif op == 4:
            prot = ClientProt.OPLOC4_V2
            buf.p2_alt2(loc.x)
            buf.p1_alt1(0)
            buf.p2_alt1(loc_id)
            buf.p2_alt1(loc.z)
            buf.p1_alt2(0)
        else:
            raise AssertionError(op)
        self.assertTrue(self.dispatcher.handle(session, prot[0], buf.to_bytes()))
        self.assertIsNotNone(session.interaction)
        if operate:
            process_interaction(session, self.map_loader, self.bus, 9)

    def assert_live(self, *locs):
        for loc in locs:
            self.assertEqual(self.world.live_loc_is(loc.x, loc.z, loc.level, loc.id),
                             (loc.shape, loc.angle), loc)

    @unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_catalog_matches_tsps_on_cache_2796(self):
        catalog = self.doors.catalog
        mappings = [
            sorted(catalog.closed_to_open.items()),
            sorted(catalog.open_to_closed.items()),
            sorted(catalog.double_families.items()),
            sorted(catalog.double_partners.items()),
            sorted(catalog.double_open_ids.items()),
            sorted(catalog.same_wall),
            sorted(catalog.own_tile),
        ]
        # TSPS d0aa2a86 buildDoorCatalog() over revision 243 cache 2796.
        digest = sha256(json.dumps(mappings, separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(digest, "58a1fa2cf58e11186b3beb66a10f07b604b605216922aa03e5124711f05c5a4c")

    def test_catalog_named_pair_and_explicit_override_precedence(self):
        closed, opened, override = 900001, 900002, 900003
        loc_types = {
            closed: {"name": "Door", "models": ((100,),), "ops": {1: "Open"}},
            opened: {"name": "Door", "models": ((100,),), "ops": {1: "Close"}},
            override: {"name": "Door", "models": ((200,),), "ops": {1: "Close"}},
        }
        symbols = {"test_closed": closed, "test_open": opened}
        data = deepcopy(DOOR_DATA)
        # Partial custom rule data must still use the content's original door names.
        data["names"] = ["Not a door name"]
        catalog = DoorCatalog(loc_types, symbols, data, DOOR_NAMES)
        self.assertEqual(catalog.closed_to_open[closed], opened)
        self.assertEqual(catalog.open_to_closed[opened], closed)
        data["singleOpen"].append([closed, override])
        catalog = DoorCatalog(loc_types, symbols, data, DOOR_NAMES)
        self.assertEqual(catalog.closed_to_open[closed], override)
        self.assertEqual(catalog.open_to_closed[override], closed)
        self.assertEqual(catalog.open_to_closed[opened], closed)

    def test_browser_release_runs_once_through_native_input_and_tick(self):
        from net.browser_server import relay_input

        self.place_cached(*RELEASE_GATE)
        loc = RELEASE_GATE[0]
        player = self.player(loc.x, loc.z)
        player.logged_in = True
        seeds = [1, 2, 3, 4]
        writer = Mock(drain=AsyncMock())
        native = NativeClientR243(None, writer, seeds, 1)

        async def messages():
            yield json.dumps(dict(type="loc_interact", op=1, id=loc.id, x=loc.x, z=loc.z))

        asyncio.run(relay_input(messages(), native, player, self.server))
        writer.write.assert_called_once()
        reader = PacketReader(IsaacRandom(seeds), ClientProt)
        player.incoming_packets = deque(reader.decode_all(writer.write.call_args.args[0]))
        inputs = PlayerInputProcess({}, self.dispatcher, self.bus, None, Mock())
        with patch.object(self.doors, "operate", wraps=self.doors.operate) as operate:
            inputs.process(player)
            operate.assert_not_called()
            process_interaction(player, self.map_loader, self.bus, 9)
            process_interaction(player, self.map_loader, self.bus, 10)
            operate.assert_called_once()
            self.assertEqual(operate.call_args.args[-1], "release")
        self.assertIsNone(player.interaction)
        self.assertEqual({leaf.id for leaf in self.doors.open_doors}, {60761, 60762})
        self.assertEqual(len(self.world._revert_queue), 1)

    def test_guild_checks_level_and_worn_apron_before_opening(self):
        self.start_skills()
        self.place_cached(GUILD_DOOR)
        player = self.player(GUILD_DOOR.x, GUILD_DOOR.z)
        player.stats = {STAT_CRAFTING: [39]}
        get_inv(player, INV_INVENTORY)[0] = (1757, 1)
        with patch.object(self.doors, "operate", wraps=self.doors.operate) as operate:
            self.click(player, GUILD_DOOR)
            self.assertIn("level of 40", self.messages.call_args.args[1])
            player.stats[STAT_CRAFTING][0] = 40
            self.click(player, GUILD_DOOR)
            self.assertIn("brown apron", self.messages.call_args.args[1])
            operate.assert_not_called()
            self.assert_live(GUILD_DOOR)
            get_inv(player, INV_WORN)[4] = (1757, 1)
            self.click(player, GUILD_DOOR)
            operate.assert_called_once()
        self.assertEqual({leaf.id for leaf in self.doors.open_doors}, {3271})
        self.world.process_reverts(510, [])
        self.assert_live(GUILD_DOOR)

    @unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_yanille_house_portal_uses_visible_variant_and_exits_the_composed_garden(self):
        self.start_skills()
        regions = instance_region.InstanceRegionManager(self.map_loader)
        regions.loc_world = self.world
        self.enterContext(patch.object(current_world(), "instance_regions", regions))
        portal = Loc(15482, 2542, 3097, 0, 10, 2)
        self.place_cached(portal)
        player = self.player(2543, 3096)
        player.ui = InterfaceState(self.bus)
        player.packet_writer = Mock()
        player.writer = Mock()
        player.stats = init_stats()
        player.varps.get_varbit.return_value = 0
        player.poh_house = House(location="YANILLE", build_mode=False)
        self.assertEqual(self.dispatcher._resolve_multiloc(player, portal.id), 30172)
        for clicked in (portal.id, 30172):
            with self.subTest(clicked=clicked):
                self.click(player, portal, visible_id=clicked)
                self.assertTrue(player.ui.contains_overlay(IF_LOADING))
                self.assertEqual(regions.region_count, 1)
                x, z, level = player.poh_active.portal_tile
                self.assertEqual(self.world.live_loc_is(x, z, level, 4525), (10, 1))
                self.click(player, Loc(4525, x, z, level, 10, 1))
                self.assertEqual((player.cur_x, player.cur_z, player.cur_level), (2543, 3096, 0))
                self.assertFalse(player.ui.contains_overlay(IF_LOADING))
                self.assertEqual(regions.region_count, 0)
                self.assertIsNone(player.poh_active)
                self.assertIsNone(self.world.live_loc_is(x, z, level, 4525)[0])

    def test_house_uses_room_edges_and_overworld_uses_shared_door_snapshots(self):
        self.start_skills()
        left = Loc(13100, 3203, 3200, 0, 0, 3)
        right = Loc(13101, 3204, 3200, 0, 0, 3)
        for leaf in (left, right):
            self.world.place_loc(leaf.x, leaf.z, leaf.level, leaf.id, leaf.shape, leaf.angle)
        player = self.player(left.x, left.z)
        player.poh_active = object()
        with (patch("content.skills.construction.construction._synth_sound") as sound,
              patch.object(self.doors, "operate", wraps=self.doors.operate) as operate):
            self.click(player, left)
            self.assert_live(left.moved(13102, (0, -1), 0), right.moved(13103, (0, -1), 2))
            sound.assert_called_once_with(player, 62)
            player.cur_z -= 1
            self.click(player, left.moved(13102, (0, -1), 0))
            player.cur_z += 1
            self.assert_live(left, right)
            operate.assert_not_called()
            self.assertFalse(self.world._revert_queue)
            player.poh_active = None
            self.click(player, left)
            opened = next(iter(self.doors.open_doors))
            self.click(self.player(opened.x, opened.z), opened)
            self.assertEqual([call.args[-1] for call in operate.call_args_list], ["open", "close"])
            self.assert_live(left, right)
            self.assertFalse(self.doors.open_doors)
            self.assertFalse(self.world._revert_queue)

    def test_fremennik_house_door_uses_both_matching_open_variants(self):
        self.start_skills()
        left = Loc(13107, 3200, 3203, 0, 0, 0)
        right = Loc(13109, 3200, 3204, 0, 0, 0)
        for leaf in (left, right):
            self.world.place_loc(leaf.x, leaf.z, leaf.level, leaf.id, leaf.shape, leaf.angle)
        player = self.player(left.x, left.z)
        player.poh_active = object()
        with patch("content.skills.construction.construction._synth_sound"):
            self.click(player, left)
            opened = left.moved(13108, (-1, 0), 3), right.moved(13110, (-1, 0), 1)
            self.assert_live(*opened)
            player.cur_x, player.cur_z = opened[1].x, opened[1].z
            self.click(player, opened[1])
            self.assert_live(left, right)

    def test_two_worlds_keep_independent_snapshots_and_reverts(self):
        other = DoorAndGateTests()
        self.addCleanup(other.doCleanups)
        other.setUp()
        for world in (self, other):
            world.place_cached(*METAL_GATE)
        clicked = METAL_GATE[0]
        self.click(self.player(clicked.x, clicked.z), clicked)
        other.assert_live(*METAL_GATE)
        self.assertFalse(other.world._revert_queue)
        other.click(other.player(clicked.x, clicked.z), clicked)
        opened = next(iter(self.doors.open_doors))
        self.click(self.player(opened.x, opened.z), opened)
        self.assert_live(*METAL_GATE)
        self.assertFalse(self.world._revert_queue)
        other.assert_live(opened)
        other.world.process_reverts(510, [])
        other.assert_live(*METAL_GATE)
        self.assertFalse(other.doors.open_doors)

    def test_releasing_a_gate_forgets_both_leaves_without_restoring_them(self):
        self.place_cached(*METAL_GATE)
        gate = METAL_GATE[0]
        self.click(self.player(gate.x, gate.z), gate)
        self.assertEqual(len(self.doors.open_doors), 2)
        self.world.clear_rect(gate.x - 2, gate.z - 2, gate.x + 3, gate.z + 3)
        self.assertFalse(self.doors.open_doors)
        self.world.process_reverts(510, [])
        self.assertFalse(self.world._changes)

    def test_manual_gate_sound_reaches_only_observers_in_its_world(self):
        self.place_cached(*WOODEN_GATE)
        gate = WOODEN_GATE[0]
        self.click(self.player(gate.x, gate.z), gate)
        opened = next(iter(self.doors.open_doors))
        listener = self.player(gate.x, gate.z)
        listener.build_center_x, listener.build_center_z = gate.x, gate.z
        listener.fully_ready = True
        listener.packet_writer = Mock()
        self.server._players[1] = listener
        with (patch.object(current_world(), "_players", {}),
              patch("engine.game.loc_world._send_sound_area_to") as sound):
            self.click(self.player(opened.x, opened.z), opened)
            sound.assert_not_called()
            key = (gate.x >> 3, gate.z >> 3, 0)
            PlayerZoneUpdateProcessor(self.world)._send_transient(listener, {key}, 1)
        sound.assert_called_once()
        self.assertIs(sound.call_args.args[0], listener)

    def test_queued_click_cannot_toggle_replacement(self):
        self.place_cached(PALACE_DOOR)
        loc = PALACE_DOOR
        player = self.player(loc.x, loc.z)
        self.click(player, loc, operate=False)
        self.world.swap_loc(loc.x, loc.z, loc.level, loc.id, loc.shape, loc.angle, LOCKED_DOOR.id)
        with patch.object(self.doors, "operate", wraps=self.doors.operate) as operate:
            process_interaction(player, self.map_loader, self.bus, 9)
            operate.assert_not_called()
        self.assertIsNone(player.interaction)
        self.assert_live(loc._replace(id=LOCKED_DOOR.id))
        self.assertFalse(self.world._revert_queue)

    def test_duplicate_exact_door_registration_is_rejected(self):
        from content.generic.locs.doors import on_door_op1

        on_door_op1(self.bus, GUILD_DOOR.id, Mock())
        with self.assertRaises(ValueError):
            on_door_op1(self.bus, GUILD_DOOR.id, Mock())

    def test_stale_open_state_cannot_restore_removed_leaf(self):
        self.place_cached(*METAL_GATE)
        clicked = METAL_GATE[0]
        self.click(self.player(clicked.x, clicked.z), clicked)
        removed, survivor = self.doors.open_doors
        self.world.remove_loc(removed.x, removed.z, removed.level,
                              removed.id, removed.shape, removed.angle)
        with patch.object(self.world, "play_loc_sound") as sound:
            self.world.process_reverts(510, [])
        sound.assert_not_called()
        self.assertFalse(self.doors.open_doors)
        self.assertFalse(self.world._revert_queue)
        self.assert_live(survivor)
        self.assertEqual(self.world.live_loc_is(removed.x, removed.z, removed.level, removed.id),
                         (None, None))
        for original in METAL_GATE:
            self.assertEqual(self.world.live_loc_is(
                original.x, original.z, original.level, original.id), (None, None))

    def test_successful_auto_close_plays_one_sound_and_clears_state(self):
        self.place_cached(*METAL_GATE)
        clicked = METAL_GATE[0]
        self.click(self.player(clicked.x, clicked.z), clicked)
        state = next(iter(self.doors.open_doors.values()))
        sample = state.closed[0]
        expected_sound = self.doors._default_sound(state.closed_id, False)
        with patch.object(self.world, "play_loc_sound") as sound:
            self.world.process_reverts(510, [])
            self.world.process_reverts(511, [])
        sound.assert_called_once_with(sample.x, sample.z, sample.level, expected_sound, [])
        self.assert_live(*METAL_GATE)
        self.assertFalse(self.doors.open_doors)
        self.assertFalse(self.world._revert_queue)

    def test_double_pair_uses_the_first_adjacent_family_member(self):
        left, right = METAL_GATE
        world = self.world
        # Geometry from the TSPS family search. A second copy of the clicked
        # leaf sits west, the first direction probed by Doors.plugin.js.
        decoy = left._replace(x=left.x - 1)
        for loc in (left, right, decoy):
            world.loc_angles[loc.x, loc.z, loc.level, loc.id] = (loc.shape, loc.angle)
        family = self.doors.catalog.double_families[left.id]
        self.assertIsNone(self.doors._catalog_double_partner(left, left.id, family))
        world.loc_angles.pop((decoy.x, decoy.z, decoy.level, decoy.id))
        self.assertEqual(self.doors._catalog_double_partner(left, left.id, family), right)

    def test_metal_gate_restores_its_own_ids_on_manual_and_timed_close(self):
        for gate in (METAL_GATE, REVERSED_METAL_GATE):
            self.place_cached(*gate)
            clicked = gate[1]
            player = self.player(clicked.x, clicked.z)
            self.click(player, clicked)
            self.assertEqual({loc.id for loc in self.doors.open_doors}, {1571, 1572})
            opened = next(loc for loc in self.doors.open_doors if loc.id == 1572)
            if gate == REVERSED_METAL_GATE:
                self.assertEqual((opened.x, opened.z, opened.angle), (2933, 3319, 0))
            player = self.player(opened.x, opened.z)
            self.click(player, opened)
            self.assert_live(*gate)
            self.assertFalse(self.doors.open_doors)
            self.assertFalse(self.world._revert_queue)

        self.world.begin_cycle(20)
        player = self.player(METAL_GATE[0].x, METAL_GATE[0].z)
        self.click(player, METAL_GATE[0])
        self.world.process_reverts(519, [])
        self.assertTrue(self.doors.open_doors)
        self.world.process_reverts(520, [])
        self.assert_live(*METAL_GATE)
        self.assertFalse(self.doors.open_doors)

    def test_locked_door_reply_replaces_previous_request_and_checks_position(self):
        from content.generic.locs.locked_doors import LockedDoors

        doors = LockedDoors()
        doors.startup(EventBus(), self.server)
        player = self.player(LOCKED_DOOR.x, LOCKED_DOOR.z)

        def click(loc_id):
            doors.refuse(dict(handled=False, loc=SimpleNamespace(id=loc_id), session=player))

        with patch("content.generic.locs.locked_doors._send_synth_sound") as sound, \
                patch("content.generic.locs.locked_doors.npc_dialogue"):
            click(11763)
            click(LOCKED_DOOR.id)
            sound.assert_called_once()
            sound.reset_mock()
            process_queues(player)
            sound.assert_not_called()
            click(11763)
            player.cur_x += 1
            process_queues(player)
            sound.assert_not_called()
            click(11763)
            click(11763)
            process_queues(player)
            sound.assert_called_once_with(player, 2402)

    def test_varrock_palace_retains_id_and_op_and_locked_door_stays_shut(self):
        self.place_cached(PALACE_DOOR, LOCKED_DOOR)
        player = self.player(PALACE_DOOR.x, PALACE_DOOR.z)
        self.click(player, PALACE_DOOR)
        (opened,) = self.doors.open_doors
        self.assertEqual(opened, Loc(32464, 3222, 3478, 0, 0, 0))
        player = self.player(opened.x, opened.z)
        self.click(player, opened)
        self.assert_live(PALACE_DOOR)
        player = self.player(LOCKED_DOOR.x, LOCKED_DOOR.z)
        self.click(player, LOCKED_DOOR)
        self.messages.assert_called_with(player, "The door is securely locked.")
        self.assert_live(LOCKED_DOOR)

    def test_wooden_hinge_and_extension_turn_together_and_restore(self):
        self.place_cached(*WOODEN_GATE)
        player = self.player(WOODEN_GATE[1].x, WOODEN_GATE[1].z)
        self.click(player, WOODEN_GATE[1])
        opened = (Loc(12988, 3188, 3280, 0, 0, 0), Loc(12989, 3188, 3281, 0, 0, 0))
        self.assert_live(*opened)
        player = self.player(opened[1].x, opened[1].z)
        self.click(player, opened[1])
        self.assert_live(*WOODEN_GATE)

    def test_varrock_fence_gate_keeps_clipping_and_closes_two_ticks_after_open(self):
        self.place_cached(*VARROCK_CLOSED)
        clicked = VARROCK_CLOSED[0]
        player = self.player(clicked.x, clicked.z)
        self.click(player, clicked)
        self.assert_live(*VARROCK_OPEN)
        self.assertFalse(can_travel(self.world.collision, 0, clicked.x, clicked.z, -1, 0))
        self.assertEqual(player.cur_x, clicked.x)
        self.world.process_reverts(11, [])
        process_interaction(player, self.map_loader, self.bus, 10)
        self.assertEqual((player.cur_x, player.cur_z), (clicked.x - 1, clicked.z))
        player.player_info_state.set_walk.assert_called_once_with(-1, 0)
        self.assert_live(*VARROCK_OPEN)
        self.world.process_reverts(12, [])
        self.assert_live(*VARROCK_CLOSED)

    def test_al_kharid_free_crossing_is_same_tick_and_keeps_real_clipping(self):
        self.place_cached(*AL_KHARID)
        south, north = AL_KHARID
        player = self.player(north.x, north.z, stage=100)
        clipping = self.world.collision.get(north.x, north.z, 0)
        self.click(player, north, visible_id=44051)
        self.assertEqual((player.cur_x, player.cur_z), (north.x - 1, north.z))
        player.player_info_state.set_walk.assert_called_once_with(-1, 0)
        self.assert_live(*AL_KHARID)
        self.assertEqual(self.world.collision.get(north.x, north.z, 0), clipping)
        self.assertFalse(can_travel(self.world.collision, 0, north.x, north.z, -1, 0))
        visuals = dict(self.world.visual_changes())
        self.assertEqual(visuals[north.x, north.z, 0, 0]["id"], 38848)
        self.assertEqual(visuals[south.x - 1, south.z, 0, 0]["id"], 1573)
        self.assertEqual(visuals[north.x - 1, north.z, 0, 0]["id"], 1573)

        # A player entering the zone after the initial packets sees the same swing.
        processor = PlayerZoneUpdateProcessor(self.world)
        with patch("engine.game.loc_world._send_loc_add_to") as send:
            processor._send_zone_persistent(player, (north.x >> 3, north.z >> 3, 0))
        self.assertEqual([call.args[1] for call in send.call_args_list], [38848, 38848, 1573, 1573])
        self.world.process_reverts(11, [])
        self.assertEqual(dict(self.world.visual_changes()), visuals)
        self.world.process_reverts(12, [])
        self.assertEqual(dict(self.world.visual_changes()), self.world._changes)
        self.assert_live(*AL_KHARID)

    def toll_player(self):
        south = AL_KHARID[0]
        player = self.player(south.x - 1, south.z)
        player.ui = InterfaceState(self.bus)
        player.packet_writer = Mock()
        player.writer = Mock()
        player.logged_in = True
        player.incoming_packets = deque()
        get_inv(player, INV_INVENTORY)[0] = (995, 14)
        return player

    def reply(self, player, interface, child, sub):
        (opcode, _), payload = client_encoders.resume_pause_button(interface << 16 | child, sub)
        player.incoming_packets.append((opcode, payload))
        self.inputs.process(player)
        self.inputs.logout_process.queue_logout.assert_not_called()

    def test_al_kharid_delayed_replies_cancel_without_payment_or_movement(self):
        self.place_cached(*AL_KHARID)
        south = AL_KHARID[0]
        replies = ((217, 5, -1), (231, 5, -1), (219, 1, 3), (217, 5, -1))
        for step, reply in enumerate(replies):
            with self.subTest(step=step):
                player = self.toll_player()
                self.click(player, south, visible_id=44052)
                for earlier in replies[:step]:
                    self.reply(player, *earlier)
                self.assertTrue(player.ui.contains_modal(reply[0]))
                delay(player, 2)
                self.reply(player, *reply)
                self.assertFalse(player.ui.modals)
                self.assertEqual(player._delay_ticks, 2)
                process_queues(player)
                process_queues(player)
                self.reply(player, *reply)
                self.assertFalse(player.ui.modals)
                self.assertEqual(inv_count(get_inv(player, INV_INVENTORY), 995), 14)
                self.assertEqual(player.cur_x, south.x - 1)

    def test_al_kharid_decline_and_information_finish_without_crossing(self):
        self.place_cached(*AL_KHARID)
        south = AL_KHARID[0]
        for pick, answer, response in (
            (1, "No, thank you. I'll walk around.", "Ok suit yourself."),
            (2, "Who does my money go to?", "The money goes to the city of Al-Kharid."),
        ):
            with self.subTest(pick=pick):
                player = self.toll_player()
                self.click(player, south, visible_id=44052)
                for reply in ((217, 5, -1), (231, 5, -1), (219, 1, pick), (217, 5, -1), (231, 5, -1)):
                    self.assertTrue(player.ui.contains_modal(reply[0]))
                    self.reply(player, *reply)
                packets = [call.args[:2] for call in player.packet_writer.send_raw.call_args_list]
                self.assertIn(interface_output.set_text(217, 6, answer), packets)
                self.assertIn(interface_output.set_text(231, 6, response), packets)
                self.assertFalse(has_chat_dialog(player))
                self.assertFalse(player.ui.modals)
                process_queues(player)
                process_interaction(player, self.map_loader, self.bus, 10)
                self.assertEqual(inv_count(get_inv(player, INV_INVENTORY), 995), 14)
                self.assertEqual((player.cur_x, player.cur_z), (south.x - 1, south.z))
                self.assert_live(*AL_KHARID)

    def test_al_kharid_late_payment_cannot_replace_walk_or_new_dialogue(self):
        self.place_cached(*AL_KHARID)
        south = AL_KHARID[0]
        for action in ("walk", "replace"):
            with self.subTest(action=action):
                player = self.toll_player()
                self.click(player, south, visible_id=44052)
                for reply in ((217, 5, -1), (231, 5, -1), (219, 1, 3)):
                    self.reply(player, *reply)
                self.assertTrue(player.ui.contains_modal(217))
                if action == "walk":
                    destination = (south.x - 3, south.z)
                    (opcode, _), payload = encode_game_click(MoveGameClick(*destination, 0))
                    player.incoming_packets.append((opcode, payload))
                else:
                    mesbox(player, "Replacement", None)
                self.reply(player, 217, 5, -1)
                process_queues(player)
                if action == "walk":
                    self.assertEqual((player.target_x, player.target_z), destination)
                    self.assertTrue(player.client_route_requested)
                else:
                    self.assertTrue(player.ui.contains_modal(229))
                    self.reply(player, 229, 4, -1)
                self.assertFalse(has_chat_dialog(player))
                self.assertFalse(player.ui.modals)
                self.assertEqual(inv_count(get_inv(player, INV_INVENTORY), 995), 14)
                self.assert_live(*AL_KHARID)

    def test_al_kharid_east_guard_rechecks_coins_and_location_on_final_continue(self):
        self.place_cached(*AL_KHARID)
        south = AL_KHARID[0]
        for reason in ("coins", "position"):
            with self.subTest(reason=reason):
                player = self.toll_player()
                player.cur_x = south.x
                self.click(player, south, visible_id=44052)
                self.reply(player, 217, 5, -1)
                self.assertIn(interface_output.set_npc_head(231, 2, 4288),
                              [call.args[:2] for call in player.packet_writer.send_raw.call_args_list])
                self.reply(player, 231, 5, -1)
                for child, row in ((5, 1), (1, 0), (1, 4)):
                    self.reply(player, 219, child, row)
                    self.assertTrue(player.ui.contains_modal(219))
                self.reply(player, 219, 1, 3)
                bag = get_inv(player, INV_INVENTORY)
                if reason == "coins":
                    bag[0] = (995, 9)
                else:
                    player.cur_x += 2
                self.reply(player, 217, 5, -1)
                if reason == "coins":
                    self.assertTrue(player.ui.contains_modal(217))
                    self.reply(player, 217, 5, -1)
                self.assertFalse(has_chat_dialog(player))
                self.assertEqual(inv_count(bag, 995), 9 if reason == "coins" else 14)
                self.assert_live(*AL_KHARID)

    def test_al_kharid_requires_toll_and_dialogue_crosses_on_next_tick(self):
        self.place_cached(*AL_KHARID)
        south = AL_KHARID[0]
        player = self.player(south.x - 1, south.z)
        self.click(player, south, op=4, visible_id=44052)
        self.messages.assert_called_with(player, "You don't have enough coins.")
        self.assertEqual(player.cur_x, south.x - 1)

        player = self.toll_player()
        bag = get_inv(player, INV_INVENTORY)
        self.click(player, south, visible_id=44052)
        self.reply(player, 217, 5, -1)
        self.assertTrue(player.ui.contains_modal(231))
        self.assertIn(interface_output.set_npc_head(231, 2, 4287),
                      [call.args[:2] for call in player.packet_writer.send_raw.call_args_list])
        self.reply(player, 231, 5, -1)
        self.reply(player, 219, 1, 3)
        self.assertEqual(inv_count(bag, 995), 14)
        self.reply(player, 217, 5, -1)
        self.reply(player, 217, 5, -1)
        self.assertFalse(player.ui.modals)
        self.assertEqual(player.cur_x, south.x - 1)
        self.assertEqual(inv_count(bag, 995), 4)
        process_queues(player)
        process_interaction(player, self.map_loader, self.bus, 10)
        self.assertEqual(player.cur_x, south.x)
        player.player_info_state.set_walk.assert_called_once_with(1, 0)

    def test_al_kharid_paid_click_on_other_leaf_keeps_shared_overlay_open(self):
        self.place_cached(*AL_KHARID)
        south, north = AL_KHARID
        player = self.player(south.x - 1, south.z)
        get_inv(player, INV_INVENTORY)[0] = (995, 20)
        self.click(player, south, op=4, visible_id=44052)
        self.assertEqual(player.cur_x, south.x)
        self.assertEqual(inv_count(get_inv(player, INV_INVENTORY), 995), 10)
        overlay = dict(self.world.visual_changes())
        self.assertEqual(overlay[north.x - 1, north.z, 0, 0]["id"], 1574)

        self.world.begin_cycle(11)
        other = self.player(north.x, north.z, stage=110)
        self.click(other, north, visible_id=44051)
        self.assertEqual(other.cur_x, north.x - 1)
        self.world.process_reverts(12, [])
        self.assertEqual(dict(self.world.visual_changes()), overlay)
        self.world.process_reverts(13, [])
        self.assertEqual(dict(self.world.visual_changes()), self.world._changes)
        self.assert_live(*AL_KHARID)

    def test_wall_end_is_excluded_for_closed_leaf_only(self):
        loc = METAL_GATE[0]
        self.place_cached(*METAL_GATE)
        player = self.player(loc.x, loc.z)
        self.click(player, loc, operate=False)
        self.assertEqual(player.interaction.block_access_flags, 5)
        process_interaction(player, self.map_loader, self.bus, 9)
        opened = next(loc for loc in self.doors.open_doors if loc.id == 1571)
        player = self.player(opened.x, opened.z)
        self.click(player, opened, operate=False)
        self.assertEqual(player.interaction.block_access_flags, 0)
        collision = CollisionFlagMap()
        collision.set(3200, 3201, 0, 0)
        self.assertTrue(reached(collision, 0, 3200, 3201, 3200, 3200, 1, 1, 1, 0, 0, 0))
        self.assertFalse(reached(collision, 0, 3200, 3201, 3200, 3200, 1, 1, 1, 0, 0, 5))

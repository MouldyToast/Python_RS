"""Revision 243 door operations through the packet dispatcher and world tick."""

from tests.movement_fixture import movement_processor
from or_cache.types.object_server_type import ObjectServerType
from engine.plugin.scripts.script_context import script_context
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
from api.player.player import Player
import unittest
from unittest.mock import Mock, patch

from api.cache.cache_store import CacheStore
from api.parsers.entity_defs import EntityDefs
from api.parsers.multiloc_builder import build_multiloc_table
from content.generic.locs.al_kharid_gate import AlKharidGate, CLOSED as AL_KHARID
from api.locs.door_catalog import DoorCatalog
from api.locs.door_state import Loc
from content.generic.locs.door_data import DOOR_DATA, DOOR_NAMES
from content.generic.locs.door_mechanics import VARROCK_CLOSED, VARROCK_OPEN
from content.generic.locs.doors import DoorPairScript
from content.generic.locs.locked_doors import LockedDoors
from engine.events.event_bus import EventBus
from engine.game.inv import INV_INVENTORY, get_inv, inv_count
from api.registry.zone.zone_update_map import ZoneUpdateMap
from engine.game.loc_world import LocWorld
from engine.game.player_queue import process_queues
from engine.routefinder.step_validator import StepValidator
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.map.map_loader import GameMapLoader
from engine.map.zone.zone_key import ZoneKey
from tests.zone_fixture import zone_processor
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from engine.routefinder.reach_strategy import reached
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ClientProt
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE
from web.cache_transport import validate_cache


METAL_GATE = (Loc(1727, 2816, 3182, 0, 0, 0), Loc(1728, 2816, 3183, 0, 0, 0))
REVERSED_METAL_GATE = (Loc(1728, 2933, 3320, 0, 0, 3), Loc(1727, 2934, 3320, 0, 0, 3))
WOODEN_GATE = (Loc(12986, 3188, 3279, 0, 0, 1), Loc(12987, 3189, 3279, 0, 0, 1))
PALACE_DOOR = Loc(32464, 3222, 3479, 0, 0, 3)
LOCKED_DOOR = Loc(9563, 3012, 3189, 0, 0, 2)


class DoorAndGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.defs = EntityDefs(Path(__file__).resolve().parents[1] / "data/osrs-dumps").load()
        cls.cache = CacheStore(TEST_CACHE) if TEST_CACHE else None
        if cls.cache:
            cls.addClassCleanup(cls.cache.close)
            validate_cache(cls.cache)

    def setUp(self):
        self.bus = EventBus()
        self.messages = Mock()
        self.dispatcher = InteractionDispatcher(self.defs, None, send_message=self.messages, players={})
        self.dispatcher.bus = self.bus
        self.map_loader = GameMapLoader(self.cache) if self.cache else None
        if self.map_loader:
            self.world = LocWorld(self.map_loader.collision, self.map_loader._ensure_loc_types(),
                                  updates=ZoneUpdateMap(), loc_zones=self.map_loader.loc_zones)
            self.world.loc_angles = self.map_loader.loc_angles
        else:
            palace_locs = {
                loc_id: ObjectServerType(loc_id, name=self.defs.locs[loc_id].name, models=((15236,),),
                                         actions=self.defs.locs[loc_id].ops)
                for loc_id in (PALACE_DOOR.id, PALACE_DOOR.id + 1)
            }
            self.world = LocWorld(CollisionFlagMap(), palace_locs, updates=ZoneUpdateMap())
            self.map_loader = SimpleNamespace(collision=self.world.collision)
        self.dispatcher.loc_world = self.world
        if self.cache:
            self.dispatcher._multiloc_table = build_multiloc_table(self.world.loc_types)
        else:
            self.dispatcher._multiloc_table = {
                loc.id: ("varp", 273, {0: 44052 + index}, 44050 + index)
                for index, loc in enumerate(AL_KHARID)
            }
        server = SimpleNamespace(loc_world=self.world, entity_defs=self.defs,
                                 interactions=self.dispatcher, map_loader=self.map_loader,
                                 main_process=SimpleNamespace(movement=movement_processor(self.map_loader.collision)))
        for plugin in (AlKharidGate(), DoorPairScript(), LockedDoors()):
            plugin.startup(script_context(self.bus), server)
        self.doors = self.dispatcher.door_mechanics
        if not self.cache:
            # Cache 2796 wall types used by the clipping assertions.
            for loc_id, walk, ranged in ((24560, 2, False), (24561, 2, False), (24562, 1, True),
                                         (44598, 2, True), (44599, 2, True)):
                self.world.loc_types[loc_id] = ObjectServerType(loc_id, block_walk=walk, block_range=ranged)
        self.world.begin_cycle(10)
        for target in (
            "api.player_output.ui_api.clear_pending_action",
            "content.generic.locs.door_mechanics._send_synth_sound",
            "content.generic.locs.al_kharid_gate._send_synth_sound",
            "content.generic.locs.locked_doors._send_synth_sound",
            "content.generic.locs.al_kharid_gate.inv_send",
        ):
            patcher = patch(target)
            patcher.start()
            self.addCleanup(patcher.stop)

    def visuals(self):
        zone = ZoneKey.from_absolute(AL_KHARID[0].x, AL_KHARID[0].z, 0)
        return {(loc.coords.x, loc.coords.z, loc.coords.level, loc.layer): loc
                for loc in self.world.visual_changes(zone)}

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
        player = Player(username="tester", cur_x=x, cur_z=z, prev_x=x, prev_z=z, varps=varps)
        player.player_info_state = Mock(_known_face_entity=None)
        player._collision_ref = self.world.collision
        player.current_map_clock = player.processed_map_clock = 9
        return player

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
            process_interaction(session, movement_processor(self.map_loader.collision), self.bus, 9)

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
            closed: ObjectServerType(closed, name="Door", models=((100,),), actions={1: "Open"}),
            opened: ObjectServerType(opened, name="Door", models=((100,),), actions={1: "Close"}),
            override: ObjectServerType(override, name="Door", models=((200,),), actions={1: "Close"}),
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
        self.assertFalse(StepValidator(self.world.collision).can_travel(0, clicked.x, clicked.z, -1, 0))
        self.assertEqual(player.cur_x, clicked.x)
        self.world.process_reverts(11, [])
        process_interaction(player, movement_processor(self.map_loader.collision), self.bus, 10)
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
        self.assertFalse(StepValidator(self.world.collision).can_travel(0, north.x, north.z, -1, 0))
        visuals = self.visuals()
        self.assertEqual(visuals[north.x, north.z, 0, 0].id, 38848)
        self.assertEqual(visuals[south.x - 1, south.z, 0, 0].id, 1573)
        self.assertEqual(visuals[north.x - 1, north.z, 0, 0].id, 1573)

        # A player entering the zone after the initial packets sees the same swing.
        processor = zone_processor(self.world)
        with patch("api.game_process.player.player_zone_update_processor.send") as send:
            processor._send_zone_persistent(player, ZoneKey.from_absolute(north.x, north.z, 0))
        self.assertEqual([int.from_bytes(call.args[2][2:4], "little") for call in send.call_args_list], [38848, 38848, 1573, 1573])
        self.world.process_reverts(11, [])
        self.assertEqual(self.visuals(), visuals)
        self.world.process_reverts(12, [])
        self.assertFalse(self.world._overlays.loc_count())
        self.assertNotIn((north.x - 1, north.z, 0, 0), self.visuals())
        self.assert_live(*AL_KHARID)

    def test_al_kharid_requires_toll_and_dialogue_crosses_on_next_tick(self):
        self.place_cached(*AL_KHARID)
        south = AL_KHARID[0]
        player = self.player(south.x - 1, south.z)
        self.click(player, south, op=4, visible_id=44052)
        self.messages.assert_called_with(player, "You don't have enough coins.")
        self.assertEqual(player.cur_x, south.x - 1)

        bag = get_inv(player, INV_INVENTORY)
        bag[0] = (995, 14)
        with (
            patch("content.generic.locs.al_kharid_gate.player_dialogue") as own,
            patch("content.generic.locs.al_kharid_gate.npc_dialogue") as guard,
            patch("content.generic.locs.al_kharid_gate.choice_dialog") as choice,
        ):
            self.click(player, south, visible_id=44052)
            own.call_args.args[2]()
            self.assertEqual(guard.call_args.args[1], 4287)
            guard.call_args.args[4]()
            choice.call_args.args[3](3)
            own.call_args.args[2]()
        self.assertEqual(player.cur_x, south.x - 1)
        self.assertEqual(inv_count(bag, 995), 4)
        player.current_map_clock = player.processed_map_clock = 10
        process_queues(player)
        process_interaction(player, movement_processor(self.map_loader.collision), self.bus, 10)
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
        overlay = self.visuals()
        self.assertEqual(overlay[north.x - 1, north.z, 0, 0].id, 1574)

        self.world.begin_cycle(11)
        other = self.player(north.x, north.z, stage=110)
        self.click(other, north, visible_id=44051)
        self.assertEqual(other.cur_x, north.x - 1)
        self.world.process_reverts(12, [])
        self.assertEqual(self.visuals(), overlay)
        self.world.process_reverts(13, [])
        self.assertFalse(self.world._overlays.loc_count())
        self.assertNotIn((north.x - 1, north.z, 0, 0), self.visuals())
        self.assert_live(*AL_KHARID)

    def test_wall_end_is_excluded_for_closed_leaf_only(self):
        loc = METAL_GATE[0]
        self.place_cached(*METAL_GATE)
        player = self.player(loc.x, loc.z)
        self.click(player, loc, operate=False)
        self.assertEqual(player.interaction.block_access_flags, 5)
        process_interaction(player, movement_processor(self.map_loader.collision), self.bus, 9)
        opened = next(loc for loc in self.doors.open_doors if loc.id == 1571)
        player = self.player(opened.x, opened.z)
        self.click(player, opened, operate=False)
        self.assertEqual(player.interaction.block_access_flags, 0)
        collision = CollisionFlagMap()
        collision.set(3200, 3201, 0, 0)
        self.assertTrue(reached(collision, 0, 3200, 3201, 3200, 3200, 1, 1, 1, 0, 0, 0))
        self.assertFalse(reached(collision, 0, 3200, 3201, 3200, 3200, 1, 1, 1, 0, 0, 5))

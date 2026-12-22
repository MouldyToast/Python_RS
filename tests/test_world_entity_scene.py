"""Synthetic scene descriptors exercise existing packet plumbing without game data."""
from engine.world import current_world
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from api.cache.world_entity_repository import WorldEntityType
from api.instances.world_entity_scene import WorldEntityScene
from api.sailing import boat_scene, static_ships, deck_entry
from api.sailing.boat_manager import BoatRecord
from api.sailing.boat_collision import BoatHull
from content.skills.sailing import sailing_shipyard
from net.rebuild import world_entity_payload
from net.worldentity_codecs import add_local_boat, tracked_world_views


class WorldEntitySceneTests(unittest.TestCase):
    def setUp(self):
        self.definition = WorldEntityType(123, base_plane=2, base_x_offset=-16,
                                           bounds_width=700, bounds_height=900, bounds_x=64, bounds_y=-128,
                                           idle_animation_id=77)
        self.repository = {123: self.definition}
        self.region = SimpleNamespace(base_x=6400, base_z=64)
        self.boat_type = SimpleNamespace(we_type_id=123, subscene_size=(2, 3),
                                         template_zone=(100, 200), hp_npc_pos=(1, 2, 0),
                                         hp_npc_id=42, hp_npc_index=32, shipyard_fine_offset=(0, 0),
                                         sail=object())
        self.session = SimpleNamespace(username="Fixture", worldentity_ride=(50, 80, 80, 0),
                                       build_center_x=80, build_center_z=80,
                                       player_info_state=SimpleNamespace())

    def test_definition_is_independent_of_packet_zone_dimensions(self):
        scene = WorldEntityScene.resolve(123, (2, 3), self.repository)
        self.assertIs(scene.definition, self.definition)
        payload = scene.local_add(50, 10240, 10240, 0, 600, 80, 80)
        self.assertEqual(payload, add_local_boat(50, 123, 2, 3, 10240, 10240, 0, 600, 80, 80))
        self.assertEqual(tracked_world_views(payload, {}), {50: (123, 2, 3)})
        lookup = boat_scene.make_zone_lookup(self.boat_type, self.region)
        self.assertEqual(scene.rebuild(self.region, lookup),
                         world_entity_payload(6400, 64, 2, 3, zone_lookup=lookup))

    def test_invalid_definition_or_record_dimensions_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Missing world entity definition 999"):
            WorldEntityScene.resolve(999, (2, 3), self.repository)
        with self.assertRaisesRegex(ValueError, "definition ID"):
            WorldEntityScene(999, 2, 3, self.definition)
        scene = WorldEntityScene.resolve(123, (2, 3), self.repository)
        with self.assertRaisesRegex(ValueError, "does not match"):
            BoatRecord(50, object(), None, self.region, 123, 3, 2, b"", None, lambda _: (), scene=scene)

    def test_live_embark_and_restored_pose_use_same_config_definition(self):
        dock = SimpleNamespace(level=0)
        with (patch.object(boat_scene, "place_deck_locs", return_value=()),
              patch.object(boat_scene, "alloc_boat_instance", return_value=self.region),
              patch.object(boat_scene, "next_we_index", return_value=50),
              patch.object(boat_scene, "build_deck_loc_packets", return_value=[]),
              patch.object(deck_entry, "register_live_boat") as register,
              patch.object(boat_scene, "dock_pose", return_value=(10240, 10300, 600))):
            for pose in (None, (10304, 10400, 777)):
                with self.subTest(pose=pose):
                    deck_entry.enter_owner_deck(
                        self.session, self.boat_type, dock, object(), slot=1, acceleration=1, base_speed=2,
                        pose=pose, restoring=pose is not None, world_entity_types=self.repository,
                    )
                    record = register.call_args.args[0]
                    self.assertIs(record.scene.definition, self.definition)
                    self.assertEqual(record.state.hull, BoatHull(700, 900, 64, -128))
                    pending = self.session.player_info_state._we_pending
                    self.assertEqual(tracked_world_views(pending[0], {}), {50: (123, 2, 3)})
                    self.assertEqual(record.rebuild_payload, pending[1])
                    self.assertEqual((record.state.fine_x, record.state.fine_z, record.state.angle),
                                     pose or (10240, 10300, 600))

    def test_index_wrap_skips_live_allocations(self):
        with (patch.object(current_world(), "next_we_index", 65535),
              patch.object(current_world(), "live_boats", {65535: object(), 1024: object()})):
            self.assertEqual(boat_scene.next_we_index(), 1025)

    def test_preview_and_fixed_scene_retain_metadata_without_movement_state(self):
        with (patch.object(boat_scene, "alloc_boat_instance", return_value=self.region),
              patch.object(boat_scene, "next_we_index", return_value=50),
              patch.object(sailing_shipyard, "_build_shipyard_deck_locs", return_value=[])):
            sailing_shipyard._prepare_shipyard_entity(self.session, self.boat_type, object(),
                                                     world_entity_types=self.repository)
        scene = self.session._shipyard_scene
        self.assertIs(scene.definition, self.definition)
        self.assertEqual(tracked_world_views(self.session.player_info_state._we_pending[0], {}),
                         {50: (123, 2, 3)})
        self.assertFalse(hasattr(self.session, "sailing_boat"))
        spec = static_ships.StaticShipSpec(123, (100, 200), (2, 3), (0, 0, 0))
        with (patch.object(boat_scene, "alloc_boat_instance", return_value=self.region),
              patch.object(static_ships, "next_we_index", return_value=50),
              patch.object(static_ships, "get_live_boat", return_value=None),
              patch.object(static_ships, "register_live_boat"),
              patch.object(current_world(), "static_ships", {})):
            ship = static_ships.spawn(spec, 1000, 2000, world_entity_types=self.repository)
        self.assertEqual(ship.boat.scene, scene)
        self.assertFalse(hasattr(ship.boat.state, "hull"))

    def test_failed_preview_and_fixed_rebuild_release_only_pending_deck(self):
        spec = static_ships.StaticShipSpec(123, (100, 200), (2, 3), (0, 0, 0))
        self.session.worldentity_ride = None
        with (patch.object(boat_scene, "alloc_boat_instance", return_value=self.region),
              patch.object(boat_scene, "get_region_manager") as manager,
              patch.object(WorldEntityScene, "rebuild", side_effect=ValueError("layout")),
              patch.object(current_world(), "static_ships", {}),
              patch.object(current_world(), "next_we_index", 50)):
            for spawn in (
                lambda: sailing_shipyard._prepare_shipyard_entity(
                    self.session, self.boat_type, object(), world_entity_types=self.repository),
                lambda: static_ships.spawn(spec, 1000, 2000, world_entity_types=self.repository),
            ):
                with self.subTest(spawn=spawn):
                    manager.reset_mock()
                    with self.assertRaisesRegex(ValueError, "layout"):
                        spawn()
                    manager.return_value.free.assert_called_once_with(self.region)
                    self.assertFalse(current_world().static_ships)
                    self.assertIsNone(self.session.worldentity_ride)
                    self.assertIsNone(getattr(self.session, "_shipyard_region", None))

    def test_wire_ranges_do_not_silently_truncate(self):
        for size in ((0, 1), (1, 0), (-1, 2), (16, 2), (2, 16)):
            with self.subTest(size=size), self.assertRaisesRegex(ValueError, "invalid zone dimensions"):
                WorldEntityScene.resolve(123, size)
        for type_id in (-1, 65536):
            with self.subTest(type_id=type_id), self.assertRaisesRegex(ValueError, "unsigned-short range"):
                WorldEntityScene.resolve(type_id, (2, 3))
        self.assertEqual(WorldEntityScene.resolve(65535, (15, 15)).size_z, 15)

    def test_preview_rebuild_reuses_registered_scene_and_packet_order(self):
        from net.protocol_defs_r243 import ServerProt
        scene = WorldEntityScene.resolve(123, (2, 3), self.repository)
        self.session._shipyard_scene = scene
        self.session._shipyard_region = self.region
        new = SimpleNamespace(base_x=6600, base_z=64)
        deck = [(ServerProt.SET_NPC_UPDATE_ORIGIN, b"\x01\x02", "fixture deck")]
        with (patch.object(boat_scene, "alloc_boat_instance", return_value=new),
              patch.object(sailing_shipyard, "_build_shipyard_deck_locs", return_value=deck)):
            staged = sailing_shipyard._stage_hull_preview(self.session, self.boat_type, 1, object())
        region, packets = staged
        self.assertIs(region, new)
        self.assertIs(self.session._shipyard_region, self.region)
        self.assertIs(self.session._shipyard_scene, scene)
        self.assertEqual([p[0] for p in packets], [ServerProt.SET_NPC_UPDATE_ORIGIN,
                         ServerProt.REBUILD_WORLDENTITY_V2, ServerProt.NPC_INFO_LARGE_V6,
                         ServerProt.SET_NPC_UPDATE_ORIGIN])
        self.assertEqual(packets[1][1], scene.rebuild(new, boat_scene.make_zone_lookup(self.boat_type, new)))

    def test_preview_rejects_incompatible_layout_before_allocating(self):
        self.session._shipyard_scene = WorldEntityScene.resolve(123, (2, 3), self.repository)
        self.session._shipyard_region = self.region
        with (patch.object(boat_scene, "alloc_boat_instance") as alloc,
              patch.object(sailing_shipyard, "mes"),
              self.assertLogs(sailing_shipyard.logger, level="WARNING")):
            self.boat_type.subscene_size = (3, 2)
            self.assertIsNone(sailing_shipyard._stage_hull_preview(self.session, self.boat_type, 1, object()))
            alloc.assert_not_called()
        self.assertIs(self.session._shipyard_region, self.region)

    def test_server_rejects_missing_config_before_loading_game_state(self):
        from game_server import GameServer
        with (patch("api.cache.world_entity_repository.WorldEntityRepository", return_value={}),
              patch("api.cache.db_repository.DbRepository") as db,
              self.assertRaisesRegex(ValueError, "Missing world entity definition")):
            GameServer(object())
        db.assert_not_called()

    def test_server_rejects_invalid_hull_bounds_before_loading_game_state(self):
        from game_server import GameServer
        with (patch("api.cache.world_entity_repository.WorldEntityRepository",
                    return_value={1: WorldEntityType(1, bounds_width=0, bounds_height=384)}),
              patch("api.cache.db_repository.DbRepository") as db,
              self.assertRaisesRegex(ValueError, "invalid sailing hull bounds")):
            GameServer(object())
        db.assert_not_called()

    def test_generated_scene_packets_reach_tick_builder_in_order(self):
        from net.player_info import build_tick_packets
        from net.protocol_defs_r243 import ServerProt
        from net.zone_codecs import full_header

        self.session.player_info_state.tick_count = 0
        self.session.player_info_state.stage_tick = lambda: (b"actors", lambda: None)
        deck = [(*full_header(6400, 64, 6400, 64, 0), "fixture deck")]
        with (patch.object(boat_scene, "place_deck_locs", return_value=()),
              patch.object(boat_scene, "alloc_boat_instance", return_value=self.region),
              patch.object(boat_scene, "next_we_index", return_value=50),
              patch.object(boat_scene, "build_deck_loc_packets", return_value=deck),
              patch.object(deck_entry, "register_live_boat")):
            deck_entry.enter_owner_deck(self.session, self.boat_type,
                SimpleNamespace(level=0), object(), slot=1, acceleration=1, base_speed=2,
                pose=(10240, 10300, 600), world_entity_types=self.repository)
        pending = self.session.player_info_state._we_pending
        packets = []

        def send(prot, payload, context):
            packets.append((prot, bytes(payload)))
            return b""

        build_tick_packets(SimpleNamespace(send_raw=send), self.session.player_info_state,
                           80, 80, 0, build_center_x=80, build_center_z=80)
        order = [prot for prot, _ in packets]
        self.assertLess(order.index(ServerProt.WORLDENTITY_INFO_V7), order.index(ServerProt.PLAYER_INFO_V2))
        rebuild = order.index(ServerProt.REBUILD_WORLDENTITY_V2)
        self.assertLess(order.index(ServerProt.PLAYER_INFO_V2), rebuild)
        self.assertEqual(packets[rebuild][1], pending[1])
        self.assertEqual(packets[rebuild + 1][0], ServerProt.NPC_INFO_LARGE_V6)
        self.assertEqual(packets[rebuild + 2], deck[0][:2])
        self.assertIsNone(self.session.player_info_state._we_pending)

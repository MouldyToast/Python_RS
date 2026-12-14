"""Synthetic scene descriptors exercise existing packet plumbing without game data."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from api.cache.world_entity_repository import WorldEntityType
from api.instances.world_entity_scene import WorldEntityScene
from api.sailing import boat_scene, static_ships
from api.sailing.boat_manager import BoatRecord
from content.skills.sailing import sailing_shipyard
from net.rebuild import world_entity_payload
from net.worldentity_codecs import add_local_boat, tracked_world_views


class WorldEntitySceneTests(unittest.TestCase):
    def setUp(self):
        self.definition = WorldEntityType(123, base_plane=2, base_x_offset=-16,
                                           bounds_width=700, bounds_height=900,
                                           idle_animation_id=77)
        self.repository = {123: self.definition}
        self.region = SimpleNamespace(base_x=6400, base_z=64)
        self.boat_type = SimpleNamespace(we_type_id=123, subscene_size=(2, 3),
                                         template_zone=(100, 200), hp_npc_pos=(1, 2, 0),
                                         hp_npc_id=42, hp_npc_index=32, stats={},
                                         hull=object(), sail=object())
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
        with (patch.object(boat_scene, "_place_deck_locs", return_value=()),
              patch.object(boat_scene, "build_deck_loc_packets", return_value=[]),
              patch.object(boat_scene, "register_live_boat") as register,
              patch.object(boat_scene, "dock_pose", return_value=(10240, 10300, 600))):
            for pose in (None, (10304, 10400, 777)):
                with self.subTest(pose=pose):
                    boat_scene.prepare_worldentity_embark(self.session, self.region, self.boat_type,
                                                          dock, object(), acceleration=1, base_speed=2,
                                                          pose=pose, world_entity_types=self.repository)
                    record = register.call_args.args[0]
                    self.assertIs(record.scene.definition, self.definition)
                    self.assertIs(record.state.hull, self.boat_type.hull)
                    pending = self.session.player_info_state._we_pending
                    self.assertEqual(tracked_world_views(pending[0], {}), {50: (123, 2, 3)})
                    self.assertEqual(record.rebuild_payload, pending[1])
                    self.assertEqual((record.state.fine_x, record.state.fine_z, record.state.angle),
                                     pose or (10240, 10300, 600))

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
        with (patch.object(static_ships, "alloc_boat_instance", return_value=self.region),
              patch.object(static_ships, "next_we_index", return_value=50),
              patch.object(static_ships, "get_live_boat", return_value=None),
              patch.object(static_ships, "register_live_boat"),
              patch.object(static_ships, "_ships", {})):
            ship = static_ships.spawn(spec, 1000, 2000, world_entity_types=self.repository)
        self.assertEqual(ship.boat.scene, scene)
        self.assertFalse(hasattr(ship.boat.state, "hull"))

from engine.world import current_world
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from content.skills.sailing import sailing_static_ship_hooks as hooks
from api.sailing import static_ships as ships
from content.skills.sailing.sailing_static_ships import ZENITH
from content.skills.sailing import sailing_gangplank as gangplank
from api.sailing.boat_collision import BoatHull
from engine.events.event_bus import EventBus
from engine.game.movement import occupy_player_tile
from engine.routefinder.collision_flags import BLOCK_NPCS
from engine.routefinder.collision_map import CollisionFlagMap
from api.sailing.boat import BoatState
from api.sailing.boarding import attach_deck
from api.sailing.boat_manager import BoatRecord, integrate_boats
from net.worldentity_info import WorldEntityTracker


class StaticShipOptionTests(unittest.TestCase):
    def setUp(self):
        self.session = SimpleNamespace(player_index=1, cur_x=3050, cur_z=3193, cur_level=0,
                                       we_tracker=WorldEntityTracker())
        pose = SimpleNamespace(fine_x=3054 << 7, fine_z=3193 << 7, angle=0, level=0)
        region = SimpleNamespace(base_x=6432, base_z=32)
        self.boat = BoatRecord(1024, pose, None, region, 9, 2, 4, b"", None, lambda _: ())
        self.ship = ships.StaticShip(ZENITH, self.boat)
        self.bus = EventBus()
        self.enterContext(patch.object(current_world(), "static_ships", {1024: self.ship}))
        self.enterContext(patch.object(current_world(), "live_boats", {1024: self.boat}))

    def test_board_and_leave_move_occupancy_to_deck_not_root_anchor(self):
        player = self.session
        player.player_info_state = Mock()
        collision = player._collision_ref = CollisionFlagMap()
        shore = player.cur_x, player.cur_z, player.cur_level
        dx, dz, level = self.ship.spec.boarding_tile
        deck = self.boat.region.base_x + dx, self.boat.region.base_z + dz, level
        anchor = 3054, 3193, 0
        for tile in (shore, deck, anchor):
            collision.set(*tile, 0)
        occupy_player_tile(player)
        self.assertIsNone(ships.board(player, self.ship))
        self.assertEqual(collision.get(*shore), 0)
        self.assertEqual(collision.get(*anchor), 0)
        self.assertEqual(collision.get(*deck), BLOCK_NPCS)
        self.assertTrue(ships.leave(player))
        self.assertEqual(collision.get(*deck), 0)
        self.assertEqual(collision.get(*shore), BLOCK_NPCS)

    def test_option_rejects_untracked_reused_private_and_unreachable_entities(self):
        board = self.enterContext(patch.object(ships, "board"))
        notify = self.enterContext(patch.object(hooks, "mes"))
        hooks.interact(self.session, 1024, 1, self.bus)
        self.session.we_tracker.allocations[1024] = object()
        hooks.interact(self.session, 1024, 1, self.bus)
        self.session.we_tracker.allocations[1024] = self.boat.allocation
        self.boat.visibility_owner = object()
        hooks.interact(self.session, 1024, 1, self.bus)
        board.assert_not_called()
        notify.assert_not_called()
        self.boat.visibility_owner = self.session
        self.session.cur_x -= 8
        hooks.interact(self.session, 1024, 1, self.bus)
        notify.assert_called_once_with(self.session, "You can't reach that ship.")
        board.assert_not_called()

    def test_boarding_hook_can_refuse_and_save_restores_shore_position(self):
        self.session.we_tracker.allocations[1024] = self.boat.allocation
        later = Mock()
        self.bus.subscribe_unbound("sailing:static-ship-boarded", later)

        def move(session, x, z, level):
            session.cur_x, session.cur_z, session.cur_level = x, z, level

        self.enterContext(patch.object(ships, "telejump", side_effect=move))
        boarding = Mock(side_effect=lambda event: setattr(event, "cancel", True))
        self.bus.subscribe_unbound("sailing:static-ship-boarding", boarding)
        hooks.interact(self.session, 1024, 1, self.bus)
        later.assert_not_called()
        self.assertEqual(self.session.cur_x, 3050)
        boarding.side_effect = None
        hooks.interact(self.session, 1024, 1, self.bus)
        later.assert_called_once_with(player=self.session, ship=self.ship)
        self.assertEqual((self.session.cur_x, self.session.cur_z, self.session.cur_level), (6439, 46, 1))
        ships.leave(self.session, saving=True)
        self.assertEqual((self.session.cur_x, self.session.cur_z, self.session.cur_level), (3050, 3193, 0))
        self.assertIsNone(self.session.worldentity_ride)
        self.assertFalse(self.ship.passengers)


    def test_guest_returns_to_the_moving_boat_and_logs_out_on_shore(self):
        def move(session, x, z, level):
            session.cur_x, session.cur_z, session.cur_level = x, z, level

        self.enterContext(patch.object(ships, "telejump", side_effect=move))
        guest = Mock(spec=["player_index", "cur_x", "cur_z", "cur_level", "we_tracker",
                           "sailing_return_coords"])
        guest.configure_mock(player_index=2, cur_x=6201, cur_z=41, cur_level=0,
                             we_tracker=WorldEntityTracker(), sailing_return_coords=(3050, 3193, 0))
        guest.we_tracker.allocations[1024] = self.boat.allocation
        state = BoatState(1025, 3054 << 7, 3193 << 7, 0, 1536, 128, 128, BoatHull(128, 384))
        state.target_speed = 128
        owner = SimpleNamespace(username="Owner")
        region = SimpleNamespace(base_x=6200, base_z=40)
        moving = BoatRecord(1025, state, owner, region, 0, 1, 1, b"", None, lambda _: ())
        self.enterContext(patch.object(current_world(), "live_boats",
                                {1024: self.boat, 1025: moving}))
        attach_deck(owner, moving, steering=state)
        owner.build_center_x, owner.build_center_z = 3054, 3193
        guest.build_center_x, guest.build_center_z = 3054, 3193
        attach_deck(guest, moving, guest=True)

        hooks.interact(guest, 1024, 1, self.bus)
        self.assertNotIn(guest, moving.guests)
        integrate_boats([owner, guest], 1)
        self.assertEqual(guest.worldentity_ride, (1024, 3054, 3193, 0))

        hooks.interact(guest, 1024, 1, self.bus)
        self.assertEqual((guest.cur_x, guest.cur_z, guest.cur_level), (6201, 41, 0))
        self.assertEqual(guest.worldentity_ride, (1025, 3055, 3193, 0))
        self.assertIn(guest, moving.guests)
        self.assertIsNone(guest.we_tracker.own_index)
        integrate_boats([owner, guest], 2)
        self.assertEqual(guest.worldentity_ride, (1025, 3056, 3193, 0))

        with (patch.object(gangplank, "_clear_boat_state"),
              patch.object(gangplank, "_restore_shore_ui"),
              patch.object(gangplank, "_sync_guest_count") as sync):
            gangplank.SailingPersistence().save(guest)
        sync.assert_called_once_with(moving)
        self.assertNotIn(guest, moving.guests)
        self.assertEqual((guest.cur_x, guest.cur_z, guest.cur_level), (3050, 3193, 0))
        self.assertIsNone(guest.worldentity_ride)

    def test_owner_transfer_keeps_the_tracker_and_rejects_a_reused_index(self):
        session = self.session
        session.we_tracker.allocations[1024] = self.boat.allocation
        state = BoatState(1025, 3054 << 7, 3193 << 7, 0, 0, 128, 128, BoatHull(128, 384))
        region = SimpleNamespace(base_x=6200, base_z=40)
        origin = BoatRecord(1025, state, session, region, 0, 1, 1, b"", None, lambda _: ())
        live = {1024: self.boat, 1025: origin}
        self.enterContext(patch.object(current_world(), "live_boats", live))
        self.enterContext(patch.object(ships, "telejump"))
        attach_deck(session, origin, steering=state)
        tracker = session.we_tracker
        tracker.own_index = 1025
        tracker.last[1025] = (state.fine_x, state.fine_z, state.level, state.angle)

        hooks.interact(session, 1024, 1, self.bus)
        self.assertIsNone(tracker.own_index)
        self.assertIs(tracker.allocations[1025], origin.allocation)
        hooks.interact(session, 1024, 1, self.bus)
        self.assertEqual(tracker.own_index, 1025)
        self.assertIs(session.sailing_boat, state)

        hooks.interact(session, 1024, 1, self.bus)
        replacement = BoatRecord(1025, state, None, region, 0, 1, 1, b"", None, lambda _: ())
        live[1025] = replacement
        hooks.interact(session, 1024, 1, self.bus)
        self.assertIsNone(session.worldentity_ride)
        self.assertIsNone(tracker.own_index)
        ships.telejump.assert_called_with(session, 3050, 3193, 0)

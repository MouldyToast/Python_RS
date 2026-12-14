from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from content.skills.sailing import sailing_static_ship_hooks as hooks
from content.skills.sailing import sailing_static_ships as ships
from engine.events.event_bus import EventBus
from api.sailing.boat_manager import BoatRecord
from net.worldentity_info import WorldEntityTracker


class StaticShipOptionTests(unittest.TestCase):
    def setUp(self):
        self.session = SimpleNamespace(player_index=1, cur_x=3050, cur_z=3193, cur_level=0,
                                       we_tracker=WorldEntityTracker())
        pose = SimpleNamespace(fine_x=3054 << 7, fine_z=3193 << 7, angle=0, level=0)
        region = SimpleNamespace(base_x=6432, base_z=32)
        self.boat = BoatRecord(1024, pose, None, region, 9, 2, 4, b"", None, lambda _: ())
        self.ship = ships.StaticShip(ships.ZENITH, self.boat)
        self.bus = EventBus()
        self.enterContext(patch.object(ships, "_ships", {1024: self.ship}))
        self.enterContext(patch("api.sailing.boat_manager._live_boats", {1024: self.boat}))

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

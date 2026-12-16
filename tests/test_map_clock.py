from unittest import TestCase

from engine.game.map_clock import MapClock
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from server.app.game_server_module import GameServerModule


class MapClockTests(TestCase):
    def test_injectors_own_independent_clocks(self):
        scan = PluginClasspathScan("api.cheat")
        first, second = [GameServerModule.create_injector(None, scan) for _ in range(2)]
        clock = first.get(MapClock)
        clock.tick()
        self.assertIs(first.get(MapClock), clock)
        self.assertEqual(clock.cycle, 1)
        self.assertEqual(second.get(MapClock).cycle, 0)

    def test_deadlines_and_comparisons_leave_cycle_unchanged(self):
        clock = MapClock(11)
        self.assertTrue(10 < clock <= 11)
        self.assertTrue(12 > clock >= 11)
        self.assertEqual(clock + 5, 16)
        self.assertEqual(clock - 20, -9)
        self.assertEqual(clock % 4, 3)
        self.assertEqual(clock.cycle, 11)
        self.assertEqual(MapClock(-11) % 4, -3)
        with self.assertRaises(ZeroDivisionError):
            clock % 0

    def test_saturating_deadline_and_checked_advance(self):
        maximum = 2**31 - 1
        clock = MapClock(maximum - 1)
        self.assertEqual(clock + 10, maximum)
        clock.tick()
        with self.assertRaises(OverflowError):
            clock.tick()
        self.assertEqual(clock.cycle, maximum)
        self.assertEqual(clock - (-1), -(2**31))
        self.assertEqual(MapClock(-(2**31)) + (-1), maximum)

from unittest import TestCase
from unittest.mock import Mock

from api.player.player import Player
from api.registry.player.player_registry import PlayerRegistry
from api.registry.player.zone_player_map import ZonePlayerMap
from api.registry.region.region_registry import RegionRegistry
from api.registry.zone.zone_activity_bit_set import ZonePlayerActivityBitSet
from engine.map.map_loader import GameMapLoader
from engine.map.zone.zone_key import ZoneKey
from engine.module.injector import Injector
from server.app.modules.game_module import GameModule


def world():
    graph = Injector()
    GameModule.bind(graph)
    graph.bind_instance(GameMapLoader, Mock(spec=GameMapLoader))
    return graph


class ZonePlayerMapTests(TestCase):
    def test_packed_keys_and_ordered_identity_removal(self):
        zones = ZonePlayerMap()
        key = ZoneKey.from_zone(2047, 2047, 3)
        self.assertIsNone(zones[key])
        self.assertEqual(zones.active_zone_count, 0)
        entries = zones.get_or_put(key)
        self.assertIs(entries, zones[ZoneKey(0xFFFFFF)])
        self.assertIs(entries, zones.get_or_put(ZoneKey(key.packed)))
        self.assertTrue(entries.is_empty())
        first, second, third = Player(), Player(), Player()
        entries.add(first)
        self.assertNotIn(second, entries)
        entries.add(second)
        entries.add(third)
        self.assertEqual(entries.size, 3)
        self.assertTrue(entries.remove(second))
        self.assertFalse(entries.remove(second))
        self.assertIs(entries.entries[0], first)
        self.assertIs(entries.entries[1], third)
        self.assertEqual(zones.player_count(), 2)

    def test_null_missing_duplicate_and_same_zone_change(self):
        registry = world().construct(PlayerRegistry)
        key = ZoneKey.from_zone(0, 0, 0)
        first, second = Player(), Player()
        registry.change(first, key, ZoneKey.NULL)
        self.assertEqual(list(registry.find_all(key)), [])
        self.assertEqual(registry.zones.active_zone_count, 0)
        registry.change(first, ZoneKey.NULL, key)
        registry.change(second, ZoneKey.NULL, key)
        with self.assertRaisesRegex(RuntimeError, "already registered"):
            registry.change(first, ZoneKey.NULL, key)
        first.hidden = True
        registry.change(first, key, key)
        self.assertEqual(registry.count(), 2)
        occupants = list(registry.find_all(key))
        self.assertIs(occupants[0], second)
        self.assertIs(occupants[1], first)
        self.assertIsNone(registry.zones[ZoneKey.NULL])

    def test_first_arrival_last_departure_and_retained_empty_entries(self):
        graph = world()
        bits = graph.get(ZonePlayerActivityBitSet)
        bits.flag = Mock(wraps=bits.flag)
        bits.unflag = Mock(wraps=bits.unflag)
        registry = graph.construct(PlayerRegistry)
        zone = ZoneKey.from_zone(350, 350, 0)
        first, second = Player(), Player()
        registry.change(first, ZoneKey.NULL, zone)
        entries = registry.zones[zone]
        registry.change(second, ZoneKey.NULL, zone)
        bits.flag.assert_called_once_with(zone)
        registry.change(first, zone, ZoneKey.NULL)
        bits.unflag.assert_not_called()
        self.assertTrue(bits.is_flagged(zone, zone, 0))
        registry.change(second, zone, ZoneKey.NULL)
        bits.unflag.assert_called_once_with(zone)
        self.assertFalse(bits.is_any_level_flagged(zone, zone))
        self.assertEqual(registry.count(), 0)
        self.assertEqual(registry.zones.active_zone_count, 1)
        self.assertTrue(entries.is_empty())
        registry.change(second, ZoneKey.NULL, zone)
        self.assertIs(registry.zones[zone], entries)
        self.assertTrue(bits.is_flagged(zone, zone, 0))

    def test_region_emptiness_observes_all_planes_only_in_its_world(self):
        a, b = world(), world()
        players = a.construct(PlayerRegistry)
        regions = a.get(RegionRegistry)
        other = b.get(RegionRegistry)
        left = regions.register_small().region
        right = other.register_small().region
        bits = a.get(ZonePlayerActivityBitSet)
        first, second = Player(), Player()
        start = left.south_west_zone
        end = left.north_east_zone.translate_level(3)
        players.change(first, ZoneKey.NULL, start)
        players.change(second, ZoneKey.NULL, start.translate_level(1))
        players.change(first, start, start.translate_level(2))
        self.assertFalse(bits.is_flagged(start, start, 0))
        self.assertTrue(bits.is_flagged(start, start, 1))
        self.assertTrue(bits.is_flagged(start, start, 2))
        players.change(second, start.translate_level(1), ZoneKey.NULL)
        players.change(first, start.translate_level(2), end)
        self.assertFalse(regions.is_empty(left))
        self.assertTrue(other.is_empty(right))
        self.assertEqual(b.construct(PlayerRegistry).count(), 0)
        players.change(first, end, end.translate_x(1))
        self.assertTrue(regions.is_empty(left))
        self.assertEqual(players.count(), 1)

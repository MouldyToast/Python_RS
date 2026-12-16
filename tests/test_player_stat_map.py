from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from api.account.character.stats.character_stat_applier import CharacterStatApplier
from api.account.loader.account_loader import AccountLoader
from api.account.saver.account_saving_service import AccountSavingService
from api.combat.combat_formulas.combat_formulas import combat_level
from api.player.player import Player
from api.player.stat.player_stat_extensions import stat, stat_base
from api.stats.stats import (
    NUM_STATS, STAT_ATTACK, STAT_HITPOINTS, STAT_PRAYER, _add_xp, _send_stat,
    init_stats, xp_for_level,
)
from game_server import PlayerSession
from tests.test_character_identity import account_world


class PlayerStatMapTests(TestCase):
    def test_defaults_precision_bounds_and_reset(self):
        player = Player()
        stats = player.stat_map
        self.assertIs(player.stats, stats)
        self.assertIsNot(Player().stat_map, stats)
        self.assertEqual((stat(player, 0), stat_base(player, 0), stats.get_xp(0)), (1, 1, 0))
        stats.set_current_level(0, 0)
        stats.set_base_level(0, 7)
        stats.set_fine_xp(0, 12349)
        self.assertEqual(stats.get_xp(0), 123)
        self.assertEqual(stats.to_fine_xp(1.25), 125)
        stats.set_xp(0, stats.MAX_XP)
        for invalid in (-1, stats.MAX_FINE_XP + 1):
            with self.assertRaises(ValueError):
                stats.set_fine_xp(0, invalid)
        self.assertEqual(stats.get_fine_xp(0), 20_000_000_000)
        stats.clear()
        self.assertEqual((stat(player, 0), stat_base(player, 0), stats.get_fine_xp(0)), (1, 1, 0))
        self.assertIsNone(player.to_save_dict()["stats"])

    def test_loader_and_saver_preserve_independent_values_and_replace_existing_rows(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        graph = account_world(root)
        loader = graph.get(AccountLoader)
        self.assertIs(loader.applier.stat_applier, graph.get(CharacterStatApplier))
        session = PlayerSession("Guest", 1, None, None, None, None, player_info_state=Mock())
        stats = session.player.stat_map
        init_stats(stats)
        self.assertEqual(stats.get_base_level(STAT_HITPOINTS), 10)
        self.assertEqual(stats.get_fine_xp(STAT_HITPOINTS), 115400)
        stats.set_base_level(STAT_PRAYER, 70)
        old = {"stat": STAT_ATTACK, "vis_level": 11, "base_level": 7, "fine_xp": 65099}
        loader.apply_entity(session, {"stats": [old]})
        self.assertIs(session.stats, stats)
        self.assertEqual(len(stats), NUM_STATS)
        self.assertEqual(stats.get_base_level(STAT_PRAYER), 1)
        self.assertEqual(stats[STAT_ATTACK], [11, 65099])
        self.assertEqual(stats.get_base_level(STAT_ATTACK), 7)
        level = combat_level(stats)
        stats[STAT_ATTACK] = [0, 65099]
        self.assertEqual(combat_level(stats), level)
        self.assertTrue(graph.get(AccountSavingService).save(session))
        other = account_world(root).get(AccountLoader)
        saved = other.load("Guest")
        self.assertEqual(saved["stats"][0], dict(old, vis_level=0))
        returning = Player()
        other.apply_entity(returning, saved)
        self.assertEqual(stat_base(returning, STAT_ATTACK), 7)
        self.assertEqual(stat(returning, STAT_ATTACK), 0)
        self.assertEqual(returning.stat_map.get_fine_xp(STAT_ATTACK), 65099)

    @patch("api.player_output.output._msg")
    @patch("api.stats.stats._send_stat")
    def test_level_jump_updates_only_unmodified_current_levels(self, send, message):
        for visible in (0, 1, 8):
            with self.subTest(visible=visible):
                player = Player()
                player.player_info_state = Mock()
                init_stats(player.stat_map)
                player.stat_map.set_current_level(STAT_ATTACK, visible)
                _add_xp(player, STAT_ATTACK, xp_for_level(5) * 100 + 99)
                expected = 5 if visible == 1 else visible
                self.assertEqual(stat_base(player, STAT_ATTACK), 5)
                self.assertEqual(stat(player, STAT_ATTACK), expected)
                self.assertEqual(player.stat_map.get_fine_xp(STAT_ATTACK) % 100, 99)
                send.assert_called_with(player, STAT_ATTACK, expected, xp_for_level(5))
        self.assertEqual(message.call_count, 3)

    def test_xp_cap_does_not_truncate_preexisting_json_and_debug_sets_both_levels(self):
        player = Player()
        player.player_info_state = Mock()
        stats = player.stat_map
        raw = {"stat": 0, "vis_level": 92, "base_level": 99, "fine_xp": stats.MAX_FINE_XP + 42}
        graph = account_world(Path(self.enterContext(TemporaryDirectory())))
        graph.get(AccountLoader).apply_entity(player, {"stats": [raw]})
        with patch("api.player_output.output._send"):
            _add_xp(player, 0, 100)
            self.assertEqual(player.to_save_dict()["stats"][0], raw)
            _send_stat(player, 0, 35)
            self.assertEqual((stat(player, 0), stat_base(player, 0)), (35, 35))
            self.assertEqual(stats.get_xp(0), xp_for_level(35))
            stats.set_fine_xp(0, stats.MAX_FINE_XP - 5)
            with patch("api.player_output.output._msg"):
                _add_xp(player, 0, 123)
            self.assertEqual(stats.get_fine_xp(0), stats.MAX_FINE_XP)

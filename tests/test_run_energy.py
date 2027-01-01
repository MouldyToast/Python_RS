"""Run energy from player inputs through movement, saves and revision 243 output."""
from collections import deque
import json
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, skipUnless
from unittest.mock import Mock, patch

from api.account.character.character_applier import CharacterApplier
from api.cache.cache_store import CacheStore
from api.cheat.bot import _tick_bot
from api.config.refs import varbits
from api.player.player import Player
from api.stats.stats import STAT_AGILITY, init_stats, set_run_energy
from content.consumables.stamina import apply_stamina
from engine.game.inv import INV_BANK, INV_INVENTORY, INV_WORN, get_inv
from engine.game.movement import force_walk, run_movement, set_route, sync_run_varp_login, telejump, toggle_run
from engine.game.obj_type_decoder import decode_all_objs
from engine.game.player_queue import delay
from net import player_codecs
from net.client_encoders import opplayer
from tests import test_player_follow as follow
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


class RunEnergyTests(IsolatedAsyncioTestCase):
    setup_players = follow.PlayerFollowTests.setup_players
    tick = follow.PlayerFollowTests.tick

    def player(self, energy=50):
        p, = self.setup_players((0, 0), running=True)
        p.run_energy = energy
        p.stats = init_stats()
        p.varps.store.defs[varbits.stamina_duration] = (277, 21, 28)
        p.varps.store.defs[varbits.stamina_active] = (1575, 22, 22)
        return p

    def packets(self, p, opcode):
        return [c.args for c in p.packet_writer.send_raw.call_args_list if c.args[0][0] == opcode]

    async def test_two_steps_then_one_then_idle(self):
        p = self.player()
        follow.walk(p, 3, 0)
        for x, energy in ((2, 49.41), (3, 49.56), (3, 49.71)):
            self.assertEqual(await self.tick(), ((x, 0),))
            self.assertEqual(p.run_energy, energy)
        self.assertEqual(self.packets(p, 14), [player_codecs.run_energy(n) for n in (4941, 4956, 4971)])

    async def test_compact_corner_counts_two_but_blocked_second_step_recovers(self):
        p = self.player()
        set_route(p, 3241, 3219)
        p._route = deque([(3241, 3218), (3241, 3219)])
        self.assertEqual(await self.tick(), ((1, 1),))
        self.assertEqual(p.run_energy, 49.41)
        set_route(p, 3245, 3219)
        with patch("engine.game.movement.validated_step", side_effect=[(3242, 3219), None]):
            self.assertEqual(await self.tick(), ((2, 1),))
        self.assertEqual(p.run_energy, 49.56)

    async def test_last_fraction_finishes_run_then_walks_without_auto_enable(self):
        p = self.player(0.01)
        p.player_info_state.set_move_speed(2)
        p.varps.set_varp(173, 1)
        follow.walk(p, 6, 0)
        self.assertEqual(await self.tick(), ((2, 0),))
        self.assertEqual((p.running, p.run_energy, p.varps.get_varp(173)), (False, 0, 0))
        self.assertEqual(self.packets(p, 14), [player_codecs.run_energy(0)])
        p.packet_writer.reset_mock()
        toggle_run(p)
        self.assertFalse(p.running)
        self.assertTrue(p.packet_writer.send_raw.called)  # undo the client's optimistic toggle
        self.assertEqual(await self.tick(), ((3, 0),))
        self.assertEqual((p.run_energy, p.running), (0.15, False))
        toggle_run(p)
        self.assertEqual(await self.tick(), ((5, 0),))
        self.assertFalse(p.running)

    async def test_exhausted_ctrl_follow_keeps_target_and_loses_override(self):
        leader, p = self.setup_players((0, 0), (8, 0))
        p.run_energy = 0.29
        follow.click(p, opplayer(3, 1, ctrl=True))
        self.assertEqual((await self.tick())[1], (6, 0))
        self.assertIsNone(p.ctrl_run)
        self.assertEqual((await self.tick())[1], (5, 0))
        self.assertIs(p.follow_target, leader)
        self.assertEqual(p.run_energy, 0.15)

    async def test_delay_jump_and_recovery_cap(self):
        p = self.player(99.9)
        delay(p, 2)
        await self.tick()
        self.assertEqual(p.run_energy, 99.9)
        telejump(p, 3248, 3218)
        await self.tick()
        await self.tick()
        self.assertEqual(self.packets(p, 14), [player_codecs.run_energy(10000)])

    def test_stale_login_varp_cannot_revive_exhausted_or_disable_saved_run(self):
        for energy, expected in ((0, False), (0.01, True)):
            p = self.player()
            applier = CharacterApplier()
            applier.apply(p, {"running": True, "run_energy": energy})
            sync_run_varp_login(p)
            applier.apply_varps(p, {"varps": {173: int(not expected)}})
            self.assertEqual((p.running, p.varps.get_varp(173)), (expected, int(expected)))

    def test_bot_main_uses_same_run_and_recovery_phases(self):
        p = self.player()
        p.idle = 5
        p.greeted = set()
        server = SimpleNamespace(_players={}, combat_system=Mock(), player_registry=Mock(),
                                 map_loader=SimpleNamespace(collision=self.collision), bot_emotes=[])
        set_route(p, 3242, 3218)
        p._route = deque([(3242, 3218)])
        _tick_bot(p, server, Mock(), 0)
        self.assertEqual(p.run_energy_units, 4941)
        p.player_info_state.clear_pending()
        _tick_bot(p, server, Mock(), 1)
        self.assertEqual(p.run_energy_units, 4956)

    async def test_protected_obstacle_pauses_recovery_until_landing(self):
        p = self.player()
        run_movement(p, 2, lambda actor: force_walk(actor, 3242, 3218))
        self.assertEqual(await self.tick(), ((1, 0),))
        self.assertEqual(p.run_energy_units, 5000)
        self.assertEqual(await self.tick(), ((2, 0),))
        self.assertEqual(p.run_energy_units, 5015)

    def test_save_load_all_units_and_legacy_default(self):
        p = Player()
        applier = CharacterApplier()
        applier.apply(p, {"running": True})
        self.assertEqual(p.run_energy, 100)
        for n in range(10001):
            p.run_energy = n / 100
            restored = Player()
            applier.apply(restored, json.loads(json.dumps(p.to_save_dict())))
            self.assertEqual(restored.run_energy, n / 100)
        p = self.player()
        set_run_energy(p, 45.678)
        self.assertEqual(p.run_energy, 45.67)

    @skipUnless(TEST_CACHE, CACHE_REQUIRED)
    async def test_real_weights_full_energy_inventory_and_worn_only_overrides(self):
        p = self.player(100)
        cache = CacheStore(TEST_CACHE)
        self.addCleanup(cache.close)
        self.world.obj_types = decode_all_objs(cache)
        inv = get_inv(p, INV_INVENTORY)
        worn = get_inv(p, INV_WORN)
        get_inv(p, INV_BANK)[0] = (1127, 28)
        inv[:5] = [(995, 50000), (561, 9000), (1128, 30), (1127, 1), (88, 1)]
        await self.tick()
        inv[3:5] = [None, None]
        worn[10] = (88, 1)
        await self.tick()
        await self.tick()
        for slot, obj in ((0, 11850), (1, 11852), (4, 11854), (7, 11856), (9, 11858), (10, 11860)):
            worn[slot] = (obj, 1)
        await self.tick()
        self.assertEqual(self.packets(p, 16), [player_codecs.run_weight(n) for n in (10, -4, -25)])
        self.assertFalse(self.packets(p, 14))
        p.run_energy = 50
        await self.tick()
        self.assertEqual(p.run_energy, 50.19)
        worn[1] = (13340, 1)
        await self.tick()
        self.assertEqual(p.run_energy, 50.38)
        p.stats[STAT_AGILITY][0] = 99
        inv[:10] = [(1127, 1)] * 10
        follow.walk(p, 4, 0)
        await self.tick()
        self.assertEqual(p.run_energy, 49.53)
        apply_stamina(p, self.cycle.tick)
        await self.tick()
        self.assertEqual(p.run_energy, 49.28)

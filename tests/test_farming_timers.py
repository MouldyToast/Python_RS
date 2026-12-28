import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.account.character.persistence_registry import PersistenceRegistry
from api.player.player import Player
from api.skills import production_task
from content.skills.farming import farming, farming_defs as fd
from engine.events.event_bus import EventBus
from engine.game.player_queue import advance_recurring_timers, delay, process_queues, process_timers
from engine.process.player_logout_process import PlayerLogoutProcess


class FarmingTimerTests(TestCase):
    def setUp(self):
        self.clock = self.enterContext(patch.object(farming, "time"))
        self.clock.time.return_value = 99
        self.bus = EventBus()
        self.saves = PersistenceRegistry()
        self.plugin = farming.FarmingPlugin()
        self.plugin.registry = Mock()
        self.champs, self.rimmington = (
            next(p for p in fd.PATCHES if p.key == key) for key in ("champs_bush", "rimmington_bush"))
        self.bin = fd.BIN_PATCHES[0]
        self.plugin._patch_by_key = {p.key: p for p in (self.champs, self.rimmington, self.bin)}
        self.plugin._varbit_of = {self.champs.key: 4771, self.rimmington.key: 4771, self.bin.key: 4772}
        self.crops = self.plugin._crop_by_name = {c.name: c for c in fd.CROPS}
        self.plugin._register_hooks(self.bus, SimpleNamespace(persistence_registry=self.saves))

    def login(self, save):
        player = Player(varps=Mock())
        player.logged_in = True
        player.cur_x, player.cur_z = self.champs.x, self.champs.z
        self.saves.load_all(player, json.loads(json.dumps(save)))
        self.bus.publish_unbound("session_engine_login", session=player)
        return player

    def ticks(self, player, count):
        for _ in range(count):
            advance_recurring_timers(player)
            process_queues(player)
            self.bus.publish_unbound("player_tick", session=player)
            process_timers(player)

    def test_shared_display_refresh_survives_protection_and_interruption_until_logout(self):
        player = self.login({"farming": {self.champs.key: {"v": 3}}})
        write = player.varps.set_varbit
        write.assert_any_call(4771, 3)
        self.bus.publish_unbound("session_engine_login", session=player)
        write.reset_mock()
        player.cur_x, player.cur_z = self.rimmington.x, self.rimmington.z
        delay(player, 25)
        production_task.interrupt(player)
        self.ticks(player, 9)
        write.assert_not_called()
        self.ticks(player, 1)
        write.assert_any_call(4771, 0)
        self.assertEqual(write.call_count, 2)
        player.cur_x, player.cur_z = self.champs.x, self.champs.z
        self.ticks(player, 10)
        self.assertEqual(write.call_count, 4)
        write.assert_any_call(4771, 3)
        PlayerLogoutProcess({}, Mock()).queue_logout(player)
        write.reset_mock()
        self.ticks(player, 10)
        write.assert_not_called()

    def test_access_then_reconnect_counts_each_berry_once_and_finishes_bin(self):
        crop = self.crops["redberry"]
        player = self.login({"farming": {
            self.champs.key: {"c": crop.name, "v": crop.clear, "t": 100, "l": 0, "cp": 3},
            self.bin.key: {"v": 31, "t": 100, "i": 15, "k": "compost"},
        }})
        self.assertEqual(self.saves.save_all(player)["farming"][self.champs.key]["l"], 0)
        self.clock.time.return_value = 100
        bush = self.plugin._spot(player, self.champs)
        self.assertEqual((bush.v, bush.lives, bush.t), (crop.grown, 1, 2800))
        player.varps.set_varbit.assert_any_call(4771, crop.grown)
        save = self.saves.save_all(player)
        self.clock.time.return_value = 100 + 3 * 2700
        player = self.login(save)
        saved = self.saves.save_all(player)["farming"]
        self.assertEqual(saved[self.champs.key]["l"], 4)
        self.assertEqual(saved[self.bin.key], {"v": 94, "t": -1, "i": 15, "k": "compost"})
        self.clock.time.return_value += 10 * 2700
        player = self.login(self.saves.save_all(player))
        bush = self.plugin._spot(player, self.champs)
        self.assertEqual((bush.lives, bush.t), (7, -1))
        saved = self.saves.save_all(player)
        self.assertEqual(self.saves.save_all(self.login(saved)), saved)

    def test_health_check_does_not_repeat_compost_bonus(self):
        crop = self.crops["poison_ivy"]
        player = self.login({"farming": {self.champs.key: {
            "c": crop.name, "v": crop.grow[-1], "t": 100, "l": 4, "cp": 3,
        }}})
        self.clock.time.return_value = 100
        bush = self.plugin._spot(player, self.champs)
        self.assertEqual((bush.state(), bush.lives), (farming.HEALTH, 7))
        with (patch.object(self.plugin, "_begin", return_value=False),
              patch.object(farming, "stat_advance") as award, patch.object(farming, "mes")):
            with patch("content.pets.pet.try_skilling_pet") as pet:
                self.plugin._check_health(player, bush, None)
            pet.assert_called_once_with(player, self.plugin.server, self.plugin.STAT, "poison_ivy_bush")
        award.assert_called_once_with(player, self.plugin.STAT, crop.check_xp)
        self.assertEqual((bush.state(), bush.lives), (farming.GROWN, 7))

    def test_bin_can_finish_between_refreshes(self):
        player = self.login({"farming": {self.bin.key: {"v": 31, "t": 100, "i": 15, "k": "compost"}}})
        player.cur_x, player.cur_z = self.bin.x, self.bin.z
        self.clock.time.return_value = 100
        player.varps.set_varbit.reset_mock()
        for _ in range(2):
            self.assertEqual(self.plugin._bin(player, self.bin).state(), farming.BIN_READY)
        player.varps.set_varbit.assert_called_once_with(4772, 94)

    def test_stump_regains_fruit_on_fruit_cycles_and_missed_disease_kills_crop(self):
        apple = self.crops["apple"]
        tree = next(p for p in fd.PATCHES if p.type == apple.type)
        spot = farming.FarmSpot(tree, apple, apple.clear, t=100)
        spot.process(100 + 2700, self.plugin.rng)
        self.assertEqual((spot.v, spot.t), (apple.regrow[1], 100 + 5400))
        potato = self.crops["potato"]
        patch_def = next(p for p in fd.PATCHES if p.type == potato.type)
        spot = farming.FarmSpot(patch_def, potato, potato.grow[1], t=100)
        rng = Mock()
        rng.randint.return_value = 0
        spot.process(100 + 600, rng)
        self.assertEqual((spot.v, spot.t), (potato.dead[1], -1))
        rng.randint.assert_called_once_with(0, 127)

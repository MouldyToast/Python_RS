from engine.plugin.scripts.script_context import script_context
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.account.character.persistence_registry import PersistenceRegistry
from api.combat.combat_commons import CombatState
from api.combat.combat_scripts import combat_pvn
from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.parsers.entity_defs import _parse_config_dump
from content.combat.spec_attacks import try_spec_attack
from content.combat.specials import soulreaper_axe as axe
from engine.events.event_bus import EventBus
from engine.game.npc_world import Npc


class SoulreaperAxeTests(TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=_parse_config_dump(dump)))

    def setUp(self):
        self.varps = {43: 0, 300: 0, 301: 0}
        self.session = SimpleNamespace(
            username="test", worn=[None] * 14, combat=CombatState(), player_index=1,
            varps=Mock(get_varp=lambda key: self.varps.get(key, 0), set_varp=self.varps.__setitem__),
        )

    def test_melee_roll_sees_old_stacks_and_gain_restarts_decay_on_a_miss(self):
        player = self.session
        player.worn[3] = (28338, 1)
        target = Npc(7, 2790, None, 3223, 3218, 0, hp=80, max_hp=80)
        axe.set_stacks(player, 4, 90)
        with (
            patch.object(combat_pvn, "melee_rolls", return_value=(100, 80, 40)) as rolls,
            patch.object(combat_pvn, "add_combat_xp"),
            patch.object(axe, "_flush_varps"),
            patch.object(axe, "random", Mock(random=lambda: 1.0)),
        ):
            combat_pvn.queue_melee_swing(self.equipment, Mock(), player, player.combat,
                                         target, 100, "slash", "accurate")
        self.assertEqual(rolls.call_args.kwargs, {"strength_percent_bonus": 24})
        self.assertEqual(player.combat.pending_hits[0].damage, 0)
        self.assertEqual((self.varps[3784], player.combat.soulreaper_decay_tick), (5, 150))

    def test_behead_aliases_snapshot_traits_and_spend_zero_energy(self):
        player = self.session
        target = Npc(7, 2790, None, 3223, 3218, 0, hp=80, max_hp=80)
        for obj, graphic in ((25484, 2430), (28338, 2430), (33335, 4008)):
            with (
                self.subTest(obj=obj),
                patch.object(combat_pvn, "melee_rolls", return_value=(100, 80, 40)) as rolls,
                patch.object(combat_pvn, "add_combat_xp"),
                patch.object(axe, "_play_player_anim") as animate,
                patch.object(axe, "_send_player_spotanim") as spot,
                patch.object(axe, "_flush_varps"),
                patch.object(axe, "hit_chance", return_value=1) as accuracy,
                patch.object(axe, "random", Mock(random=lambda: 0, randint=Mock(return_value=52))) as rng,
            ):
                player.worn[3] = (obj, 1)
                self.varps[301] = 1
                axe.set_stacks(player, 5, 90)
                self.assertTrue(try_spec_attack(None, self.equipment, Mock(), player,
                                                player.combat, target, "melee", 100))
                self.assertEqual(rolls.call_args.kwargs, {"strength_percent_bonus": 0})
                accuracy.assert_called_once_with(160, 80)
                rng.randint.assert_called_once_with(15, 52)
                self.assertEqual(animate.call_args.args[2], 10173)
                spot.assert_called_once_with(player, graphic)
                self.assertEqual((self.varps[300], self.varps[301], self.varps[3784]), (0, 0, 0))
                self.assertEqual(player.combat.soulreaper_decay_tick, 0)
                self.assertEqual(player.combat.action_delay, 105)
                hit = player.combat.pending_hits.pop()
                self.assertEqual((hit.damage, hit.delay, hit.target_life),
                                 (52, 1, (target, target.spawn_generation)))

    def test_save_and_resume_restarts_decay_without_wielding_the_axe(self):
        server = SimpleNamespace(persistence_registry=PersistenceRegistry(), tick=200)
        bus = EventBus()
        axe.SoulreaperAxePlugin().startup(script_context(bus), server)
        player = self.session
        axe.set_stacks(player, 2, 90)
        saved = server.persistence_registry.save_all(player)
        player.combat = CombatState()
        server.persistence_registry.load_all(player, saved)
        bus.publish_unbound("player_login", session=player)
        for tick, expected in ((249, 2), (250, 1), (299, 1), (300, 0)):
            bus.publish_unbound("player_tick", session=player, tick=tick)
            self.assertEqual(self.varps[3784], expected)
        self.assertEqual(server.persistence_registry.save_all(player), {})

"""Exercise the content dispatcher through the shared special helpers."""

from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat.combat_commons import CombatState, HitType
from api.combat.combat_manager import special_attack_manager as manager
from api.combat.combat_weapon.combat_equipment import (
    EquipmentDefs, WEARPOS_QUIVER, WEARPOS_RIGHTHAND,
)
from api.combat.combat_weapon.special_attack_registry import get_spec
from api.parsers.entity_defs import _parse_config_dump
from api.stats.stats import STAT_ATTACK, STAT_STRENGTH, STAT_RANGED
from api.parsers.special_attack_definitions import load_special_attack_definitions
from content.combat.spec_attacks import try_spec_attack
from content.combat.specials import magic_longbow
from engine.events.event_bus import EventBus
from engine.game.npc_world import Npc


class SpecialAttackArchitectureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=_parse_config_dump(dump)))

    def setUp(self):
        self.varps = {43: 0, 300: 1000, 301: 1}
        self.player = SimpleNamespace(
            username="test", worn=[None] * 14, combat=CombatState(),
            cur_x=3200, cur_z=3205, cur_level=0, player_index=3,
            stats={STAT_ATTACK: (99, 0), STAT_STRENGTH: (99, 0), STAT_RANGED: (99, 0)},
            varps=Mock(get_varp=self.varps.get, set_varp=self.varps.__setitem__,
                       get_varbit=lambda _: 0),
        )
        self.npc = Npc(7, 2790, None, 3201, 3205, 0, hp=80, max_hp=80)
        self.npc_combat = SimpleNamespace(
            get=lambda _: SimpleNamespace(block_anim=-1, defence=1, defence_bonus=lambda _: 0),
            _pvn_ranged_max_hit=Mock(get_max_hit=Mock(return_value=10)),
        )

    def attack(self, mode):
        return try_spec_attack(None, self.equipment, self.npc_combat, self.player,
                               self.player.combat, self.npc, mode, 100)

    def test_cost_event_applies_before_affordability_and_payment(self):
        bus = EventBus()
        server = SimpleNamespace(bus=bus)
        self.player.worn[WEARPOS_RIGHTHAND] = (1305, 1)
        self.varps[300] = 125

        def discount(event):
            self.assertIs(event.player, self.player)
            self.assertEqual(event.base_cost, 250)
            event.cost //= 2

        bus.subscribe_unbound("special_attack_adjust_cost", discount)
        with patch("content.combat.spec_attacks._generic_melee_spec", return_value=True):
            self.assertTrue(try_spec_attack(server, self.equipment, self.npc_combat,
                                            self.player, self.player.combat, self.npc, "melee", 100))
        self.assertEqual(self.varps[300], 0)
        self.assertEqual(get_spec(1305)[1], 250)

    def test_cost_event_can_block_migrated_special_before_ammo_is_spent(self):
        bus = EventBus()
        bus.subscribe_unbound("special_attack_adjust_cost", lambda event: setattr(event, "cost", 1100))
        self.player.worn[WEARPOS_RIGHTHAND] = (859, 1)
        self.player.worn[WEARPOS_QUIVER] = (892, 3)
        with patch("content.combat.spec_attacks._msg"):
            self.assertFalse(try_spec_attack(SimpleNamespace(bus=bus), self.equipment, self.npc_combat,
                                             self.player, self.player.combat, self.npc, "ranged", 100))
        self.assertEqual((self.varps[300], self.varps[301]), (1000, 0))
        self.assertEqual(self.player.worn[WEARPOS_QUIVER], (892, 3))

    def test_registry_resolves_shared_catalogues_without_copying_profiles(self):
        definitions = load_special_attack_definitions()
        for item, (name, energy) in definitions.weapons.items():
            spec, cost = get_spec(item)
            self.assertIs(spec, definitions.profiles[name])
            self.assertEqual(cost, energy)
        self.assertIsNone(get_spec(-1))

    def test_generic_melee_keeps_energy_animation_hit_and_retaliation_order(self):
        self.player.worn[WEARPOS_RIGHTHAND] = (1305, 1)  # Dragon longsword, Cleave
        state = self.player.combat

        def check_start(*args):
            self.assertEqual((self.varps[300], self.varps[301], state.action_delay),
                             (750, 0, 105))
            self.assertEqual(state.pending_hits, [])

        with (patch.object(manager, "_play_player_anim", side_effect=check_start) as animation,
              patch.object(manager, "_send_player_spotanim") as spot,
              patch.object(manager, "_synth_sound") as sound,
              patch.object(manager, "_play_npc_anim"),
              patch.object(manager, "add_combat_xp") as xp,
              patch.object(manager.random, "random", return_value=0),
              patch.object(manager.random, "randint", return_value=10)):
            self.assertTrue(self.attack("melee"))
        self.assertEqual(animation.call_args.args[2], 1058)
        spot.assert_called_once_with(self.player, 248)
        sound.assert_called_once_with(self.player, 2529)
        self.assertEqual(xp.call_args.args[2], 10)
        hit, = state.pending_hits
        self.assertEqual((hit.damage, hit.delay, hit.hit_type), (10, 1, HitType.MELEE))
        self.assertEqual(self.npc.retaliate_queue, [(3, 101)])

    def test_crystal_halberd_sweep_uses_direction_after_item_override(self):
        self.player.worn[WEARPOS_RIGHTHAND] = (23987, 1)
        # NPC is east of the player. The old fixed colour override is west
        # (1235); the existing directional behaviour must win (1234).
        with (patch.object(manager, "_play_player_anim"),
              patch.object(manager, "_send_player_spotanim"),
              patch.object(manager, "_send_npc_spotanim") as impact,
              patch.object(manager, "_synth_sound"),
              patch.object(manager, "_play_npc_anim"),
              patch.object(manager, "add_combat_xp"),
              patch.object(manager.random, "random", return_value=0),
              patch.object(manager.random, "randint", return_value=10)):
            self.assertTrue(self.attack("melee"))
        self.assertEqual(self.varps[300], 700)
        self.assertEqual(impact.call_args.args[-1], 1234)

    def test_powershot_replaces_the_arrows_draw_and_flight(self):
        self.player.worn[WEARPOS_RIGHTHAND] = (859, 1)
        self.player.worn[WEARPOS_QUIVER] = (892, 3)
        state = self.player.combat
        common = "api.combat.method.impl.ranged_combat_method."
        with (patch.object(magic_longbow, "_play_player_anim") as animation,
              patch.object(magic_longbow, "_send_player_spotanim") as spot,
              patch.object(magic_longbow, "_synth_sound") as sound,
              patch.object(magic_longbow, "_broadcast_proj_anim") as launch,
              patch.object(magic_longbow, "spend_quiver_shot") as consume,
              patch(common + "add_ranged_xp") as xp,
              patch(common + "random.randint", return_value=10)):
            self.assertTrue(self.attack("ranged"))
        self.assertEqual((self.varps[300], self.varps[301]), (650, 0))
        self.assertEqual(animation.call_args.args[2], 426)
        spot.assert_called_once_with(self.player, 250, height=96, slot=1)
        sound.assert_called_once_with(self.player, 2536)
        shot = launch.call_args.args[1]
        self.assertEqual((shot.spotanim, shot.start_time, shot.end_time, shot.angle, shot.progress),
                         (249, 41, 51, 15, 11))
        self.assertEqual(xp.call_args.args[2], 10)
        hit, = state.pending_hits
        consume.assert_called_once_with(self.player, self.npc, WEARPOS_QUIVER, 102)
        self.assertEqual((hit.damage, hit.hit_type, hit.delay), (10, HitType.RANGED, 2))
        self.assertEqual(self.npc.retaliate_queue, [(3, 100 + hit.delay)])
        self.assertIsNotNone(hit.on_land)

from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat.combat_commons import CombatState, HitType
from api.combat.combat_formulas.pvn_formulas import PvNRangedMaxHit
from api.combat.combat_manager.ranged_ammo import check_ammo
from api.combat.combat_scripts.combat_pvn import _player_attack_mode
from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.parsers.entity_defs import _parse_config_dump
from api.stats.stats import STAT_RANGED, STAT_STRENGTH
from api.mechanics.toxins.npc_burns import NpcBurns
from content.combat.spec_attacks import try_spec_attack
from content.items.eclipse_atlatl import impact_effect


class EclipseAtlatlTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=_parse_config_dump(dump)))

    def setUp(self):
        self.session = SimpleNamespace(
            username="archer", logged_in=True, player_index=1, worn=[None] * 14,
            varps=Mock(get_varp=lambda v: {43: 1, 300: 1000, 301: 1}[v],
                       get_varbit=lambda _: 0),
            stats=[[1] for _ in range(24)], combat=CombatState(),
        )
        for slot, obj in ((0, 29035), (3, 29000), (4, 29004), (7, 29841)):
            self.session.worn[slot] = (obj, 1)
        self.npc = SimpleNamespace(
            index=2, type_id=1, spawn_generation=1, hp=100, dead=False,
            name="Target", last_combat=0, retaliate_queue=[],
        )

    def test_weapon_ammo_pairing_and_strength_damage_source(self):
        with patch("api.combat.combat_manager.ranged_ammo._msg"):
            for weapon, dart, wrong in ((29000, 28991, 29852), (29851, 29852, 28991)):
                self.assertTrue(check_ammo(self.equipment, self.session, weapon, (dart, 1)))
                for ammo in ((wrong, 1), (882, 1), None):
                    self.assertFalse(check_ammo(self.equipment, self.session, weapon, ammo))
        self.session.stats[STAT_RANGED][0] = 1
        self.session.stats[STAT_STRENGTH][0] = 90
        formula = PvNRangedMaxHit(None, self.equipment, None, None, None)
        # Isolate the damage source from the armour stats.
        with patch("api.combat.combat_formulas.pvn_formulas.worn_bonuses",
                   return_value={10: 40, 12: 100}):
            self.assertEqual(formula.compute_base_max_hit(self.session, "rapid"), 16)
            self.session.stats[STAT_RANGED][0] = 99
            self.assertEqual(formula.compute_base_max_hit(self.session, "rapid"), 16)

    def test_fired_set_and_burn_pulses(self):
        burns = NpcBurns()
        impact = impact_effect(self.session, burns)
        self.session.worn[0] = None
        server = SimpleNamespace(npc_world=Mock(get=lambda _: self.npc))
        with (patch("content.items.eclipse_atlatl._send_npc_spotanim") as spot,
              patch("content.items.eclipse_atlatl.random.random", return_value=0),
              patch("api.mechanics.toxins.npc_burns.land_hit", return_value=5) as land):
            for _ in range(6):
                impact(self.session, self.session.combat, self.npc, 0, 100)
            spot.assert_called_with(self.session, 2, 2796)
            burns.process(server, None, None, [self.session], 103)
            land.assert_not_called()
            burns.process(server, None, None, [self.session], 104)
            self.assertEqual(land.call_args.args[-1], 5)
            self.assertEqual(land.call_args.kwargs, {"encounters": None, "toxin_hitmark": 74})
            self.assertEqual(burns.consume(self.npc), 45)
            self.assertEqual(burns.consume(self.npc), 0)

    def test_lms_eclipse_rejects_incomplete_set_without_consuming_burn(self):
        self.session.worn[3] = (29851, 1)
        self.session.worn[4] = None
        server = Mock()
        with patch("content.combat.specials.eclipse_atlatl._msg") as message:
            self.assertFalse(try_spec_attack(server, self.equipment, None, self.session,
                             self.session.combat, self.npc, "magic", 101))
            message.assert_called_once()
        server.combat_system.burns.consume.assert_not_called()
        self.session.varps.set_varp.assert_not_called()
        self.assertFalse(self.session.combat.pending_hits)

    def test_eclipse_can_cast_with_empty_quiver_and_consumes_burn(self):
        burns = NpcBurns()
        for _ in range(5):
            self.assertTrue(burns.apply(self.session, self.npc, 100, severity="strong"))
        server = SimpleNamespace(
            combat_system=SimpleNamespace(burns=burns),
            weapon_attack_manager=Mock(roll_staff_accuracy=Mock(return_value=True)),
        )
        npc_combat = SimpleNamespace(_pvn_ranged_max_hit=Mock(compute_base_max_hit=lambda *_: 16))
        state = self.session.combat
        module = "content.combat.specials.eclipse_atlatl."
        with (patch(module + "_play_player_anim") as anim,
              patch(module + "_send_player_spotanim") as gfx,
              patch(module + "random.randint", return_value=50) as damage,
              patch(module + "add_magic_xp")):
            self.assertEqual(_player_attack_mode(self.equipment, {}, self.session, state),
                             ("magic", 1))
            self.assertTrue(try_spec_attack(server, self.equipment, npc_combat, self.session,
                                            state, self.npc, "magic", 101))
            anim.assert_called_once()
            self.assertEqual(anim.call_args.args[2], 11060)
            gfx.assert_called_once_with(self.session, 2797)
            damage.assert_called_once_with(25, 66)
            self.assertIsNone(self.session.worn[13])
            self.assertEqual(burns.consume(self.npc), 0)
            self.session.varps.set_varp.assert_any_call(300, 500)
            self.assertEqual(state.pending_hits[0].hit_type, HitType.MAGIC)
            self.assertEqual(state.pending_hits[0].delay, 1)
            self.assertEqual(state.action_delay, 104)

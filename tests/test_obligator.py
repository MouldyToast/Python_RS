from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat.attack_registry import WeaponRegistry, WeaponRepository
from api.combat.combat_commons import CombatState
from api.combat.combat_commons.defend_anim_data import resolve_defend_anim
from api.combat.combat_scripts.combat_pvn import _registry_weapon_attack
from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.obj_charges.obj_charges import CombatChargeManager, ObjChargeManager
from api.parsers.entity_defs import _parse_config_dump
from content.obligator import ObligatorPlugin, OBLIGATOR, UNCHARGED, VAROBJ
from engine.events.event_bus import EventBus
from engine.game.inv import INV_INVENTORY, Inv


class ObligatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=_parse_config_dump(dump)))

    def setUp(self):
        sound = patch("content.obligator._synth_sound")
        sound.start()
        self.addCleanup(sound.stop)
        charges = ObjChargeManager()
        self.registry = WeaponRegistry()
        self.server = SimpleNamespace(
            obj_charges=charges, combat_charges=CombatChargeManager(charges),
            weapon_repo=WeaponRepository(self.registry),
            combat_system=SimpleNamespace(equipment=self.equipment, npc_combat=Mock()),
            npc_world=Mock(),
        )
        self.plugin = ObligatorPlugin()
        self.plugin.startup(EventBus(), self.server)
        self.session = SimpleNamespace(
            combat=CombatState(), obj_charges={}, worn=[None] * 14,
            player_info_state=SimpleNamespace(gender=1),
            cur_x=3200, cur_z=3200, cur_level=0,
            varps=Mock(get_varp=lambda _: 1),
        )

    def test_thrust_pierces_two_npcs_and_spends_only_one_charge(self):
        self.session.worn[3] = (OBLIGATOR, 1)
        self.session.obj_charges[VAROBJ] = 1
        primary = self.npc(1, 3201, size=2)
        near = self.npc(2, 3202)
        far = self.npc(3, 3204, size=3)
        outside = self.npc(4, 3205)
        noncombatant = self.npc(5, 3202, op="Talk-to")
        self.server.npc_world.npcs_in_range.return_value = [primary, outside, far, noncombatant, near]
        defs = self.server.combat_system.npc_combat.get.return_value
        defs.defence_bonus.side_effect = {"stab": 30, "slash": 10, "crush": 20}.get
        with (
            patch("content.obligator.npc_in_multiway", return_value=True),
            patch("content.obligator.queue_melee_swing") as swing,
            patch("content.obligator._play_player_anim") as anim,
            patch("content.obligator._send_player_spotanim") as graphic,
            patch("content.obligator.mes"),
        ):
            self.assertTrue(self.attack(primary))
        self.assertEqual(self.session.combat.action_delay, 105)
        anim.assert_called_once()
        self.assertEqual(anim.call_args.args[2], 15131)
        graphic.assert_called_once_with(self.session, 4425)
        self.assertEqual([call.args[4].index for call in swing.call_args_list], [1, 2, 3])
        self.assertEqual([call.kwargs for call in swing.call_args_list], [
            {"rolls": 3, "damage_percent": 120},
            {"rolls": 3, "damage_percent": 100},
            {"rolls": 3, "damage_percent": 140},
        ])
        self.assertEqual(self.session.obj_charges[VAROBJ], 0)
        self.assertEqual(self.session.worn[3], (UNCHARGED, 1))

    def test_smash_is_single_target_three_ticks_and_does_not_spend_charges(self):
        self.session.worn[3] = (OBLIGATOR, 1)
        self.session.obj_charges[VAROBJ] = 2
        self.session.varps.get_varp = lambda _: 2
        with (
            patch("content.obligator.queue_melee_swing") as swing,
            patch("content.obligator._play_player_anim") as anim,
            patch("content.obligator._send_player_spotanim") as graphic,
        ):
            self.assertTrue(self.attack(self.npc(1, 3201)))
        self.assertEqual(self.session.combat.action_delay, 103)
        self.assertEqual(self.session.obj_charges[VAROBJ], 2)
        self.assertEqual(anim.call_args.args[2], 15130)
        graphic.assert_not_called()
        swing.assert_called_once()
        self.assertEqual(swing.call_args.kwargs, {"rolls": 1, "damage_percent": 100})
        self.assertEqual(resolve_defend_anim(OBLIGATOR, None), 15133)

    def test_uncharged_thrust_still_pierces_in_multiway(self):
        self.session.worn[3] = (UNCHARGED, 1)
        primary, secondary = self.npc(1, 3201), self.npc(2, 3202)
        self.server.npc_world.npcs_in_range.return_value = [primary, secondary]
        with (
            patch("content.obligator.npc_in_multiway", return_value=True) as multiway,
            patch("content.obligator.queue_melee_swing") as swing,
            patch("content.obligator._play_player_anim"),
            patch("content.obligator._send_player_spotanim") as graphic,
        ):
            self.assertTrue(self.attack(primary))
            self.assertEqual(swing.call_count, 2)
            self.assertTrue(all(call.kwargs == {"rolls": 1, "damage_percent": 100}
                                for call in swing.call_args_list))
            graphic.assert_called_once_with(self.session, 4426)
            swing.reset_mock()
            multiway.return_value = False
            self.assertTrue(self.attack(primary))
            swing.assert_called_once()

    def test_charging_and_partial_refund_through_item_handlers(self):
        inv = Inv(INV_INVENTORY, 4, stack="always")
        inv[0], inv[1], inv[2], inv[3] = (UNCHARGED, 1), (34669, 2), (561, 120), (560, 120)
        with (
            patch("content.obligator._get_inv", return_value=inv),
            patch("content.obligator.mes"),
            patch("api.player_output.output._send_inv"),
        ):
            self.plugin._charge(self.session, first_slot=0)
            self.assertEqual(inv[0], (OBLIGATOR, 1))
            self.assertEqual(self.session.obj_charges[VAROBJ], 60)
            self.session.obj_charges[VAROBJ] -= 1
            self.plugin._uncharge(self.session, slot=0)
        self.assertEqual(inv.slots, [(UNCHARGED, 1), (34669, 1), (561, 118), (560, 118)])
        self.assertEqual(self.session.obj_charges[VAROBJ], 0)

    def attack(self, target):
        weapon = self.session.worn[3]
        return _registry_weapon_attack(
            self.equipment, self.session, self.session.combat, target, weapon,
            self.registry.get_melee(weapon), 100, ranged=False,
        )

    @staticmethod
    def npc(index, x, size=1, op="Attack"):
        return SimpleNamespace(
            index=index, type_id=42, cur_x=x, cur_z=3200, size=size,
            level=0, dead=False, hp=100, max_hp=100, defn=SimpleNamespace(ops={2: op}),
        )

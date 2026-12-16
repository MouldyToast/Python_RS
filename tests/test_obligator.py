from engine.plugin.scripts.script_context import script_context
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.account.loader.account_loader import AccountLoader
from api.combat.attack_registry import WeaponRegistry, WeaponRepository
from api.combat.combat_commons import CombatState
from api.combat.combat_commons.defend_anim_data import resolve_defend_anim
from api.combat.combat_scripts.combat_pvn import _registry_weapon_attack
from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.parsers.entity_defs import _parse_config_dump
from api.player.player import Player
from content.items.obligator import (
    CHARGES_KEY, LEGACY_CHARGES_KEY, OBLIGATOR, UNCHARGED, ObligatorPlugin, charges, with_charges,
)
from engine.events.event_bus import EventBus
from engine.game.inv import INV_BANK, INV_INVENTORY, INV_WORN, Inv, get_inv
from engine.game.item import item_meta, item_stack


class ObligatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=_parse_config_dump(dump)))

    def setUp(self):
        sound = patch("content.items.obligator._synth_sound")
        sound.start()
        self.addCleanup(sound.stop)
        self.registry = WeaponRegistry()
        self.server = SimpleNamespace(
            weapon_repo=WeaponRepository(self.registry),
            combat_system=SimpleNamespace(equipment=self.equipment, npc_combat=Mock(), equip_ctx=object()),
            npc_world=Mock(),
        )
        self.plugin = ObligatorPlugin()
        self.bus = EventBus()
        self.plugin.startup(script_context(self.bus), self.server)
        self.session = SimpleNamespace(
            combat=CombatState(), obj_charges={}, invs={}, worn=[None] * 14,
            player_info_state=SimpleNamespace(gender=1),
            cur_x=3200, cur_z=3200, cur_level=0,
            varps=Mock(get_varp=lambda _: 1),
        )

    def test_thrust_pierces_two_npcs_and_spends_only_one_charge(self):
        self.session.worn[3] = with_charges((OBLIGATOR, 1), 1)
        primary = self.npc(1, 3201, size=2)
        near = self.npc(2, 3202)
        far = self.npc(3, 3204, size=3)
        far.defence_bonus_overrides = {"slash": 40}
        outside = self.npc(4, 3205)
        noncombatant = self.npc(5, 3202, op="Talk-to")
        self.server.npc_world.npcs_in_range.return_value = [primary, outside, far, noncombatant, near]
        defs = self.server.combat_system.npc_combat.get.return_value
        defs.defence_bonus.side_effect = {"stab": 30, "slash": 10, "crush": 20}.get
        with (
            patch("content.items.obligator.npc_in_multiway", return_value=True),
            patch("content.items.obligator.queue_melee_swing") as swing,
            patch("content.items.obligator._play_player_anim") as anim,
            patch("content.items.obligator._send_player_spotanim") as graphic,
            patch("content.items.obligator.mes"),
            patch("content.items.obligator.after_equipment_change") as refresh,
        ):
            self.assertTrue(self.attack(primary))
            refresh.assert_called_once_with(self.server.combat_system.equip_ctx, self.session,
                                            preserve_special=True)
        self.assertEqual(self.session.combat.action_delay, 105)
        anim.assert_called_once()
        self.assertEqual(anim.call_args.args[2], 15131)
        graphic.assert_called_once_with(self.session, 4425)
        self.assertEqual([call.args[4].slot_id for call in swing.call_args_list], [1, 2, 3])
        self.assertEqual([call.kwargs for call in swing.call_args_list], [
            {"rolls": 3, "damage_percent": 120, "bind_target": True},
            {"rolls": 3, "damage_percent": 100, "bind_target": True},
            {"rolls": 4, "damage_percent": 140, "bind_target": True},
        ])
        self.assertEqual(charges(self.session.worn[3]), 0)
        self.assertEqual(self.session.worn[3], (UNCHARGED, 1))

    def test_smash_is_single_target_three_ticks_and_does_not_spend_charges(self):
        self.session.worn[3] = with_charges((OBLIGATOR, 1), 2)
        self.session.varps.get_varp = lambda _: 2
        with (
            patch("content.items.obligator.queue_melee_swing") as swing,
            patch("content.items.obligator._play_player_anim") as anim,
            patch("content.items.obligator._send_player_spotanim") as graphic,
        ):
            self.assertTrue(self.attack(self.npc(1, 3201)))
        self.assertEqual(self.session.combat.action_delay, 103)
        self.assertEqual(charges(self.session.worn[3]), 2)
        self.assertEqual(anim.call_args.args[2], 15130)
        graphic.assert_not_called()
        swing.assert_called_once()
        self.assertEqual(swing.call_args.kwargs, {"rolls": 1, "damage_percent": 100, "bind_target": True})
        self.assertEqual(resolve_defend_anim(OBLIGATOR, None), 15133)

    def test_uncharged_thrust_still_pierces_in_multiway(self):
        self.session.worn[3] = (UNCHARGED, 1)
        primary, secondary = self.npc(1, 3201), self.npc(2, 3202)
        self.server.npc_world.npcs_in_range.return_value = [primary, secondary]
        with (
            patch("content.items.obligator.npc_in_multiway", return_value=True) as multiway,
            patch("content.items.obligator.queue_melee_swing") as swing,
            patch("content.items.obligator._play_player_anim"),
            patch("content.items.obligator._send_player_spotanim") as graphic,
        ):
            self.assertTrue(self.attack(primary))
            self.assertEqual(swing.call_count, 2)
            self.assertTrue(all(call.kwargs == {"rolls": 1, "damage_percent": 100, "bind_target": True}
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
            patch("content.items.obligator._get_inv", return_value=inv),
            patch("content.items.obligator.mes"),
            patch("content.items.obligator.inv_send"),
        ):
            self.plugin._charge(self.session, first_slot=0, second_slot=1)
            self.assertEqual(inv[0], (OBLIGATOR, 1))
            self.assertEqual(charges(inv[0]), 60)
            inv[0] = with_charges(inv[0], 59)
            self.plugin._uncharge(self.session, slot=0)
        self.assertEqual(inv.slots, [(UNCHARGED, 1), (34669, 1), (561, 118), (560, 118)])
        self.assertEqual(charges(inv[0]), 0)

    def test_legacy_balance_moves_once_and_item_metadata_round_trips(self):
        saved = {
            "worn": [{"slot": 3, "obj": OBLIGATOR, "count": 1}],
            "debug_inv": [{"slot": 0, "obj": OBLIGATOR, "count": 1,
                           "meta": {CHARGES_KEY: 65}}],
            "obj_charges": {LEGACY_CHARGES_KEY: 29, "other_weapon": 88},
        }
        loader = AccountLoader(None)
        player = Player()
        self.bus.publish_unbound("player_login", session=player)
        loader.apply_entity(player, saved)
        self.bus.publish_unbound("player_login", session=player)
        self.bus.publish_unbound("player_login", session=player)
        inv = get_inv(player, INV_INVENTORY)
        self.assertEqual((charges(player.worn[3]), charges(inv[0])), (29, 65))
        self.assertEqual(player.obj_charges, {"other_weapon": 88})
        reloaded = Player()
        loader.apply_entity(reloaded, player.to_save_dict())
        self.bus.publish_unbound("player_login", session=reloaded)
        self.assertEqual((charges(reloaded.worn[3]), charges(reloaded.debug_inv[0])), (29, 65))

    def test_legacy_bank_stack_only_charges_one_item(self):
        inv = get_inv(self.session, INV_BANK)
        inv[0] = (OBLIGATOR, 3)
        self.session.obj_charges[LEGACY_CHARGES_KEY] = 30
        self.bus.publish_unbound("player_login", session=self.session)
        self.assertEqual(inv[0], (OBLIGATOR, 1))
        self.assertEqual(charges(inv[0]), 30)
        self.assertEqual(inv[1], (OBLIGATOR, 2))
        self.assertIsNone(item_meta(inv[1]))
        self.assertNotIn(LEGACY_CHARGES_KEY, self.session.obj_charges)

    def test_preset_material_is_never_turned_into_plain_refunds(self):
        inv = Inv(INV_INVENTORY, 4, stack="always")
        inv[0], inv[1], inv[2], inv[3] = (
            (UNCHARGED, 1), item_stack(34669, 1, {"preset": True}), (561, 60), (560, 60),
        )
        with (
            patch("content.items.obligator._get_inv", return_value=inv),
            patch("content.items.obligator.mes") as message,
        ):
            self.plugin._charge(self.session, first_slot=0, second_slot=1)
        self.assertEqual(charges(inv[0]), 0)
        self.assertEqual(inv[2:], [(561, 60), (560, 60)])
        message.assert_called_once_with(self.session, "Preset items cannot be used for this.")

    def attack(self, target):
        weapon = self.session.worn[3]
        return _registry_weapon_attack(
            self.equipment, self.session, self.session.combat, target, weapon,
            self.registry.get_melee(weapon), 100, ranged=False,
        )

    @staticmethod
    def npc(index, x, size=1, op="Attack"):
        return SimpleNamespace(
            slot_id=index, type_id=42, cur_x=x, cur_z=3200, size=size,
            level=0, dead=False, hp=100, max_hp=100, defn=SimpleNamespace(ops={2: op}),
        )

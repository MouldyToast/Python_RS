from engine.plugin.scripts.script_context import script_context
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat.attack_registry import WeaponRegistry, WeaponRepository
from api.combat.combat_commons import CombatState, MagicAttackStyle
from api.combat.combat_scripts.combat_pvn import _player_attack_mode, magic_attack
from api.combat.combat_weapon.combat_equipment import EquipmentDefs, WEARPOS_RIGHTHAND
from api.obj_charges.obj_charges import CombatChargeManager, ObjChargeManager
from api.parsers.entity_defs import _parse_config_dump
from api.stats.stats import STAT_MAGIC
from content.items import tumekens_shadow as shadow
from engine.events.event_bus import EventBus


class TumekensShadowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=_parse_config_dump(dump)))

    def setUp(self):
        self.charges = ObjChargeManager()
        self.manager = Mock(roll_staff_accuracy=Mock(return_value=True), roll_staff_max_hit=Mock(return_value=20))
        weapons = WeaponRegistry()
        self.server = SimpleNamespace(
            weapon_repo=WeaponRepository(weapons), weapon_registry=weapons, weapon_attack_manager=self.manager,
            obj_charges=self.charges, combat_charges=CombatChargeManager(self.charges), magic_spell_registry=Mock(),
            magic_rune_manager=Mock(), spell_attack_registry=Mock(),
        )
        bus = EventBus()
        shadow.TumekensShadowChargingPlugin().startup(script_context(bus), self.server)
        shadow.TumekensShadowWeaponsPlugin().startup(script_context(bus), self.server)
        self.player = SimpleNamespace(
            player_index=1, username="Mage", hp=99, cur_x=3210, cur_z=3200, cur_level=0,
            combat=CombatState(), worn=[None] * 14, stats={STAT_MAGIC: (99, 0)},
            varps=Mock(get_varp=lambda key: 3 if key == 43 else 0, get_varbit=Mock(return_value=1)),
            obj_charges={shadow.VAROBJ: 1},
        )
        self.player.worn[WEARPOS_RIGHTHAND] = (shadow.TUMEKENS_SHADOW, 1)
        self.npc = SimpleNamespace(cur_x=3201, cur_z=3200, size=3, level=0, index=7,
                                   hp=50, dead=False, spawn_generation=4)

    def test_last_charge_dispatches_with_fixed_origin_and_queues_impact(self):
        player, npc = self.player, self.npc
        self.assertEqual(_player_attack_mode(self.equipment, {}, player, player.combat), ("magic", 10))
        module = "content.items.tumekens_shadow."
        with (
            patch(module + "_play_player_anim"),
            patch(module + "_send_player_spotanim") as cast,
            patch(module + "_broadcast_proj_anim") as broadcast,
            patch(module + "_send_npc_spotanim") as impact,
            patch(module + "_play_area_sound"),
            patch(module + "add_magic_defensive_xp") as xp,
            patch(module + "mes") as message,
        ):
            self.assertFalse(magic_attack(self.server, self.equipment, player, player.combat, npc, 100))
            cast.assert_called_once_with(player, 2125)
            shot = broadcast.call_args.args[1]
            self.assertEqual(
                (shot.spotanim, shot.start_time, shot.end_time, shot.start_height, shot.end_height,
                 shot.angle, shot.progress, shot.source_index, shot.target_index),
                (2126, 56, 142, 248, 124, 32, 40, 0, 8),
            )
            self.assertEqual((shot.start_coord, shot.end_coord), ((0, 3210, 3200), (0, 3202, 3201)))
            self.manager.set_next_attack_delay.assert_called_once_with(player.combat, 100, 5)
            self.manager.roll_staff_accuracy.assert_called_once_with(player, npc, MagicAttackStyle.Longrange)
            self.manager.roll_staff_max_hit.assert_called_once_with(player, npc, 34)
            xp.assert_called_once_with(player, 20)
            queued = self.manager.queue_magic_hit.call_args
            self.assertEqual(queued.args[-3:], (20, 142, 5))
            self.assertEqual(queued.kwargs["target_life"], (npc, 4))
            impact.assert_not_called()
            queued.kwargs["on_land"](player, player.combat, npc, 20, 105)
            impact.assert_called_once_with(player, 7, 2127, height=100)
            self.assertEqual(player.worn[WEARPOS_RIGHTHAND], (shadow.TUMEKENS_SHADOW_UNCHARGED, 1))
            message.assert_called_once_with(player, "Your Tumeken's shadow has run out of charges.")

            self.assertFalse(magic_attack(self.server, self.equipment, player, player.combat, npc, 105))
            self.assertEqual(broadcast.call_count, 1)
            self.assertEqual(message.call_args.args, (player, shadow._MSG_NO_CHARGES))

    def test_manual_spell_uses_shared_dispatch_even_with_shadow_equipped(self):
        player = self.player
        player.combat.cast_spell = 5
        spell = SimpleNamespace(obj=123)
        self.server.magic_spell_registry.get_by_component.return_value = spell
        impl = self.server.spell_attack_registry.get.return_value
        impl.attack.return_value = True
        self.assertTrue(magic_attack(self.server, self.equipment, player, player.combat, self.npc, 100))
        self.assertIs(impl.attack.call_args.args[2].spell, spell)
        self.assertIsNone(player.combat.cast_spell)
        self.assertEqual(player.obj_charges[shadow.VAROBJ], 1)

from engine.plugin.scripts.script_context import script_context
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat.attack_registry import WeaponRegistry, WeaponRepository
from api.combat.combat_commons import CombatState
from api.combat.combat_scripts.combat_pvn import _registry_weapon_attack
from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.parsers.entity_defs import _parse_config_dump
from content.items import scythe_of_vitur as scythe
from engine.events.event_bus import EventBus
from engine.game.inv import _get_inv, inv_count
from engine.game.item import item_meta, item_stack


class ScytheOfViturTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=_parse_config_dump(dump)))

    def setUp(self):
        self.registry = WeaponRegistry()
        self.bus = EventBus()
        self.server = SimpleNamespace(
            weapon_repo=WeaponRepository(self.registry),
            combat_system=SimpleNamespace(equipment=self.equipment,
                                          npc_combat=Mock(get=Mock(return_value=SimpleNamespace(block_anim=71))),
                                          equip_ctx=Mock()),
            npc_world=Mock(),
        )
        self.plugin = scythe.ScytheOfViturPlugin()
        self.plugin.startup(script_context(self.bus), self.server)
        varbits = {scythe.WELL_VARBIT: 0}
        self.player = SimpleNamespace(
            worn=[None] * 14, invs={}, varps=Mock(get_varp=Mock(return_value=0),
                                                get_varbit=varbits.get, set_varbit=varbits.__setitem__),
            cur_x=3200, cur_z=3200, cur_level=0, username="Fighter", player_index=3,
            combat=CombatState(),
        )
        self.player.worn[3] = item_stack(25736, 1, {scythe.CHARGES_KEY: 1, "copy": 2})

    @staticmethod
    def npc(index, x, z, size=1, hp=100):
        return SimpleNamespace(index=index, type_id=index, cur_x=x, cur_z=z, level=0,
                               size=size, hp=hp, max_hp=hp, dead=False, spawn_generation=3,
                               defn=SimpleNamespace(ops={2: "Attack"}), retaliate_queue=[],
                               last_combat=0)

    def swing(self, npc):
        player = self.player
        weapon = player.worn[3]
        method = self.registry.get_melee(weapon)
        return _registry_weapon_attack(self.equipment, player, player.combat, npc, weapon, method, 100, False)

    def test_three_hits_share_a_budget_and_spend_one_charge(self):
        target = self.npc(7, 3200, 3201, size=3, hp=60)
        module = "content.items.scythe_of_vitur."
        with (patch(module + "_play_player_anim") as anim, patch(module + "_synth_sound"),
              patch(module + "_play_npc_anim"), patch(module + "add_combat_xp"),
              patch(module + "melee_rolls", return_value=(2000, 100, 47)),
              patch(module + "random.random", return_value=0),
              patch(module + "random.randint", side_effect=lambda lo, hi: hi) as roll,
              patch(module + "after_equipment_change") as refresh, patch(module + "mes")):
            self.assertTrue(self.swing(target))
        self.assertEqual([call.args[1] for call in roll.call_args_list], [47, 23, 11])
        self.assertEqual([(hit.damage, hit.delay, hit.target_life) for hit in self.player.combat.pending_hits],
                         [(47, 1, (target, 3)), (13, 1, (target, 3)), (0, 1, (target, 3))])
        self.assertEqual(target.retaliate_queue, [(3, 101)])
        self.assertEqual(self.player.worn[3][0], 25738)
        self.assertEqual(item_meta(self.player.worn[3]), {"copy": 2})
        self.assertEqual(anim.call_args.args[2], 8056)
        self.assertEqual(self.player.combat.action_delay, 105)
        refresh.assert_called_once()

    def test_cleave_uses_each_victims_roll_and_only_the_forward_arc(self):
        primary = self.npc(1, 3200, 3201)
        left = self.npc(2, 3199, 3201)
        right = self.npc(3, 3201, 3201)
        behind = self.npc(4, 3200, 3199)
        self.server.npc_world.npcs_in_range.return_value = [primary, left, right, behind]
        self.player.worn[3] = (22486, 1)
        module = "content.items.scythe_of_vitur."
        with (patch(module + "_play_player_anim"), patch(module + "_synth_sound"),
              patch(module + "_play_npc_anim"), patch(module + "add_combat_xp"),
              patch(module + "in_multiway", return_value=True),
              patch(module + "npc_in_multiway", return_value=True),
              patch(module + "melee_rolls", side_effect=[(2000, 100, 42), (2000, 100, 20), (2000, 100, 32)]),
              patch(module + "random.random", side_effect=[0, 0.99999, 0]),
              patch(module + "random.randint", side_effect=lambda lo, hi: hi)):
            self.assertTrue(self.swing(primary))
        self.assertEqual([(hit.target_index, hit.damage, hit.delay) for hit in self.player.combat.pending_hits],
                         [(1, 42, 1), (2, 0, 1), (3, 8, 1)])
        self.assertEqual(self.player.worn[3], (22486, 1))

    def test_all_misses_keep_the_last_charge(self):
        target = self.npc(7, 3200, 3201, size=2)
        module = "content.items.scythe_of_vitur."
        with (patch(module + "_play_player_anim"), patch(module + "_synth_sound"),
              patch(module + "_play_npc_anim"), patch(module + "add_combat_xp"),
              patch(module + "in_multiway", return_value=False),
              patch(module + "melee_rolls", return_value=(100, 100, 47)),
              patch(module + "random.random", return_value=0.99999)):
            self.assertTrue(self.swing(target))
        self.assertEqual(self.player.worn[3][0], 25736)
        self.assertEqual(scythe.charges(self.player.worn[3]), 1)
        self.assertEqual([hit.damage for hit in self.player.combat.pending_hits], [0, 0])

    def test_well_fills_charges_and_refunds_whole_sets(self):
        inv = _get_inv(self.player)
        inv[:4] = [(22486, 1), (565, 600), (22446, 1), (22447, 2)]
        module = "content.items.scythe_of_vitur."
        with (patch(module + "mesbox") as box, patch(module + "count_dialog") as prompt,
              patch(module + "item_statement") as item_box, patch(module + "choice_dialog") as choices,
              patch(module + "inv_send"), patch(module + "_flush_varps"),
              patch("engine.game.inv._stackable_ids", return_value={565, 22447})):
            self.assertTrue(self.bus.publish("loc_op2", 32985, session=self.player))
            box.call_args.args[2]()
            prompt.call_args.args[2](3)
            self.assertEqual(scythe.well_sets(self.player), 3)
            self.assertEqual(inv[:4], [(22486, 1), None, None, None])

            self.assertTrue(self.bus.publish("loc_u", 32654, session=self.player, info={"sub": 0, "obj": 22486}))
            item_box.call_args.args[3]()
            prompt.call_args.args[2](2)
            self.assertEqual(inv[0][0], 22325)
            self.assertEqual(scythe.charges(inv[0]), 200)
            self.assertEqual(scythe.well_sets(self.player), 1)

            inv[0] = scythe.with_charges(inv[0], 137)
            self.assertTrue(self.bus.publish("loc_op1", 32654, session=self.player))
            choices.call_args.args[3](2)
            item_box.call_args.args[3]()
            choices.call_args.args[3](1)
            self.assertEqual(inv[0], (22486, 1))
            self.assertEqual(scythe.well_sets(self.player), 2)

            self.assertTrue(self.bus.publish("loc_op4", 32654, session=self.player))
            self.assertEqual(scythe.well_sets(self.player), 0)
            self.assertEqual(inv_count(inv, 565), 400)
            self.assertEqual(inv_count(inv, 22447), 2)

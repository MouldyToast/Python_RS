import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from api.account.character.character_applier import CharacterApplier
from api.account.character.stats.character_stat_applier import CharacterStatApplier
from api.combat.combat_commons import CombatState
from api.combat.combat_weapon.combat_equipment import EquipmentDefs, worn_bonuses
from api.combat.ranged.blowpipe import BlowpipeState, spend_shot
from api.parsers.entity_defs import _parse_config_dump
from api.player.player import Player
from content.combat.spec_attacks import try_spec_attack
from content.items.toxic_blowpipe import ToxicBlowpipePlugin
from engine.game.inv import INV_BANK, INV_INVENTORY, INV_WORN, get_inv


class BlowpipeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=_parse_config_dump(dump)))

    def test_two_copies_save_with_their_own_charge_state(self):
        player = Player()
        backpack = get_inv(player, INV_INVENTORY)
        state = BlowpipeState(11, 25849, 1)
        another = BlowpipeState(21, 11230, 2)
        backpack[0] = state.write((12924, 1))
        get_inv(player, INV_BANK)[0] = another.write((12924, 1))
        get_inv(player, INV_WORN)[3] = (12924, 1)
        restored = Player()
        CharacterApplier(CharacterStatApplier()).apply(restored, json.loads(json.dumps(player.to_save_dict())))
        self.assertEqual(BlowpipeState.read(get_inv(restored, INV_INVENTORY)[0]), state)
        self.assertEqual(BlowpipeState.read(get_inv(restored, INV_BANK)[0]), another)
        self.assertEqual(BlowpipeState.read(get_inv(restored, INV_WORN)[3]), BlowpipeState())

    def test_swap_returns_darts_to_freed_stack_slot(self):
        player = Player()
        backpack = get_inv(player, INV_INVENTORY)
        backpack[0] = BlowpipeState(23, 25849, 3).write((12924, 1))
        backpack[1] = (11230, 2)
        for slot in range(2, len(backpack)):
            backpack[slot] = (4151, 1)
        plugin = ToxicBlowpipePlugin()
        plugin.server = SimpleNamespace(entity_defs=self.equipment.defs)
        with (
            patch("content.items.toxic_blowpipe.inv_send"),
            patch("content.items.toxic_blowpipe._msg"),
            patch("engine.game.inv._stackable_ids", return_value={25849, 11230}),
        ):
            plugin._load(player, 0, 1)
        self.assertEqual(backpack[1], (25849, 3))
        self.assertEqual(BlowpipeState.read(backpack[0]), BlowpipeState(23, 11230, 2))

    def test_last_dart_stops_even_with_scales_left_and_last_drygore_dart_empties_it(self):
        ctx = Mock()
        for item_id, original, roll, resulting_id, final in (
            (28687, BlowpipeState(1, 25849, 1), 0, 28688, BlowpipeState(1)),
            (12924, BlowpipeState(1, 25849, 2), 1, 12926, BlowpipeState(0, 25849, 1)),
            (30373, BlowpipeState(0, 25849, 1), 1, 30373, BlowpipeState()),
        ):
            with (
                self.subTest(item_id=item_id),
                patch("api.combat.ranged.blowpipe.random.randrange", return_value=roll),
                patch("api.player_output.output._msg"),
                patch("api.inv_plugin.combat_equipment_ops.after_equipment_change") as refresh,
            ):
                worn = [None] * 14
                item = original.write((item_id, 1))
                worn[3] = item
                session = SimpleNamespace(worn=worn)
                self.assertFalse(spend_shot(session, 3, item, equip_ctx=ctx))
                self.assertEqual(worn[3][0], resulting_id)
                self.assertEqual(BlowpipeState.read(worn[3]), final)
                refresh.assert_called_once_with(ctx, session)

    def test_toxic_siphon_rolls_with_last_dart_and_heals_at_impact(self):
        item = BlowpipeState(1, 25849, 1).write((12924, 1))
        worn = [None] * 14
        worn[3] = item
        worn[13] = (11212, 1)
        values = {43: 1, 300: 1000, 301: 1}
        session = SimpleNamespace(worn=worn, username="test", cur_x=3200, cur_z=3200,
                                  slot_id=0, varps=Mock(get_varp=values.get, set_varp=values.__setitem__))
        npc = SimpleNamespace(slot_id=2, type_id=1, name="Target", size=1, level=0,
                              cur_x=3202, cur_z=3200, hp=50, last_combat=0, retaliate_queue=[])
        state = CombatState()
        defs = Mock()

        def max_hit(*args, special_multiplier):
            self.assertEqual((values[300], values[301]), (500, 1))
            self.assertIs(session.worn[3], item)
            self.assertEqual(worn_bonuses(self.equipment, session)[12], 48)
            self.assertEqual(special_multiplier, 1.5)
            return 10

        defs._pvn_ranged_max_hit.get_max_hit.side_effect = max_hit
        defs._pvn_ranged_accuracy.roll_ranged_accuracy.return_value = True
        path = "api.combat.combat_scripts.combat_pvn."
        with (
            patch(path + "_play_player_anim") as animation,
            patch(path + "_play_npc_anim"),
            patch("content.combat.specials.toxic_blowpipe._synth_sound") as sounds,
            patch(path + "_broadcast_proj_anim") as projectile,
            patch(path + "add_ranged_xp"),
            patch(path + "random.randint", return_value=10),
            patch("api.combat.ranged.blowpipe.random.randrange", return_value=1),
            patch("api.player_output.output._msg"),
            patch("content.consumables.consumables._heal") as heal,
        ):
            self.assertFalse(try_spec_attack(None, self.equipment, defs, session, state, npc, "ranged", 100))
            self.assertEqual((values[300], values[301]), (500, 0))
            self.assertEqual(sounds.call_args_list, [call(session, 2696), call(session, 800, delay=32)])
            self.assertEqual(state.action_delay, 102)
            self.assertEqual(state.pending_hits[0].venom_target, (npc, 0))
            self.assertEqual(defs._pvn_ranged_accuracy.roll_ranged_accuracy.call_args.kwargs["special_multiplier"], 2.0)
            self.assertEqual(animation.call_args.args[2], 876)
            shot = projectile.call_args.args[1]
            self.assertEqual((shot.spotanim, shot.start_time, shot.end_time), (1936, 40, 60))
            self.assertEqual((shot.source_index, shot.angle, shot.progress, shot.start_height, shot.end_height),
                             (0, 16, 64, 160, 140))
            self.assertEqual(worn[3], (12924, 1))
            self.assertEqual(worn[13], (11212, 1))
            heal.assert_not_called()
            state.pending_hits[0].on_land(session, state, npc, 3, 102)
            heal.assert_called_once_with(session, 5)

    def test_blazing_blowpipe_consumes_one_loaded_dart_and_promotes_an_accurate_zero(self):
        worn = [None] * 14
        worn[3] = BlowpipeState(10, 11230, 2).write((28687, 1))
        values = {43: 0, 300: 500, 301: 1}
        session = SimpleNamespace(
            worn=worn, username="test", cur_x=3200, cur_z=3200, cur_level=0,
            slot_id=0, varps=Mock(get_varp=values.get, set_varp=values.__setitem__),
        )
        npc = SimpleNamespace(slot_id=2, type_id=1, name="Target", size=3, level=0,
                              cur_x=3196, cur_z=3200, hp=50, last_combat=0,
                              spawn_generation=4, retaliate_queue=[])
        state = CombatState()
        defs = Mock()
        defs._pvn_ranged_max_hit.get_max_hit.return_value = 10
        defs._pvn_ranged_accuracy.roll_ranged_accuracy.return_value = True
        path = "api.combat.combat_scripts.combat_pvn."
        with (patch(path + "_play_player_anim"), patch(path + "_play_npc_anim"),
              patch("content.combat.specials.toxic_blowpipe._synth_sound"),
              patch(path + "_broadcast_proj_anim") as projectile,
              patch(path + "add_ranged_xp"), patch(path + "random.randint", return_value=0),
              patch("api.combat.ranged.blowpipe.random.randrange", return_value=1)):
            self.assertTrue(try_spec_attack(None, self.equipment, defs, session, state, npc, "ranged", 100))
        self.assertEqual(values, {43: 0, 300: 0, 301: 0})
        self.assertEqual(state.action_delay, 103)
        self.assertEqual(projectile.call_args.args[1].end_coord, (0, 3197, 3201))
        self.assertEqual(worn[3][0], 28688)
        self.assertEqual(BlowpipeState.read(worn[3]), BlowpipeState(9, 11230, 1))
        hit, = state.pending_hits
        self.assertEqual((hit.damage, hit.delay), (1, 2))
        self.assertEqual(hit.target_life, (npc, 4))
        self.assertEqual(hit.venom_target, (npc, 4))
        self.assertIsNone(hit.on_land)

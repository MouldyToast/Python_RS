import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.account.character.character_applier import CharacterApplier
from api.combat.combat_commons import CombatState
from api.combat.combat_scripts.combat_pvn import swing_ranged
from api.combat.combat_weapon.combat_equipment import EquipmentDefs, worn_bonuses
from api.combat.ranged.blowpipe import BlowpipeState, spend_shot
from api.parsers.entity_defs import _parse_config_dump
from api.player.player import Player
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
        CharacterApplier().apply(restored, json.loads(json.dumps(player.to_save_dict())))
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
        session = SimpleNamespace(worn=worn, username="test", cur_x=3200, cur_z=3200,
                                  player_index=0, varps=Mock(get_varp=lambda _: 1))
        npc = SimpleNamespace(index=2, type_id=1, name="Target", size=1, level=0,
                              cur_x=3202, cur_z=3200, hp=50, last_combat=0, retaliate_queue=[])
        state = CombatState()
        defs = Mock()

        def max_hit(*args, special_multiplier):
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
            patch(path + "_synth_sound"),
            patch(path + "_broadcast_proj_anim") as projectile,
            patch(path + "add_ranged_xp"),
            patch(path + "random.randint", return_value=10),
            patch("api.combat.ranged.blowpipe.random.randrange", return_value=1),
            patch("api.player_output.output._msg"),
            patch("content.consumables.consumables._heal") as heal,
        ):
            self.assertFalse(swing_ranged(self.equipment, defs, session, state, npc, 100,
                                          pipe_special=True))
            self.assertEqual(animation.call_args.args[2], 876)
            shot = projectile.call_args.args[1]
            self.assertEqual((shot.spotanim, shot.start_time, shot.end_time), (1936, 40, 60))
            self.assertEqual(worn[3], (12924, 1))
            self.assertEqual(worn[13], (11212, 1))
            heal.assert_not_called()
            state.pending_hits[0].on_land(session, state, npc, 3, 102)
            heal.assert_called_once_with(session, 5)

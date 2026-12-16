from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat.combat import CombatSystem
from api.combat.combat_commons.types import CombatState, FACE_RESET
from api.combat.combat_scripts import combat_nvp
from api.player.player import Player
from engine.game.npc_world import Npc


class NpcCombatOwnershipTest(unittest.TestCase):
    def setUp(self):
        self.npc = Npc(17, 42, None, 3200, 3200, 0, movement_locked=True)
        self.npc.cur_x, self.npc.cur_z = 3200, 3200
        self.npc.hp = self.npc.max_hp = 10
        self.npc_world = SimpleNamespace(npcs={17: self.npc}, collision=None)
        self.npc_world.get = self.npc_world.npcs.get
        self.server = SimpleNamespace(npc_world=self.npc_world)
        self.steps = Mock()
        self.defs = SimpleNamespace(attackrate=4, retreat_hp=0, attack_range=1)
        self.npc_combat = SimpleNamespace(get=lambda _: self.defs)
        self.first = self.make_player(1)
        self.second = self.make_player(2)

    def make_player(self, index):
        return SimpleNamespace(
            slot_id=index, username=f"player{index}",
            cur_x=3200 + index, cur_z=3200, cur_level=0,
            combat=CombatState(engaged_npcs={self.npc.slot_id}),
            player_info_state=Mock(),
        )

    def advance_attack(self, player, tick):
        combat_nvp.npc_combat_tick(
            self.server, None, self.npc_combat, player, player.combat, tick, self.steps, Mock(),
        )

    def advance_retaliation(self, player, tick):
        combat_nvp.process_retaliates(
            self.server, self.npc_combat, player, player.combat, tick,
        )

    def test_only_actual_target_can_drive_the_npc_swing(self):
        self.npc.target_index = self.second.slot_id

        with patch.object(combat_nvp, "_npc_swing") as swing:
            self.advance_attack(self.first, 100)
            swing.assert_not_called()
            self.advance_attack(self.second, 100)
            swing.assert_called_once_with(
                None, self.second, self.second.combat, self.npc, self.defs, 100, None,
            )

        self.assertNotIn(self.npc.slot_id, self.first.combat.engaged_npcs)

    def test_processing_a_non_target_preserves_another_players_due_retaliation(self):
        self.npc.retaliate_queue = [(self.second.slot_id, 100)]

        self.advance_retaliation(self.first, 100)
        self.advance_attack(self.first, 100)
        self.assertEqual(self.npc.retaliate_queue, [(self.second.slot_id, 100)])
        self.assertNotIn(self.npc.slot_id, self.first.combat.engaged_npcs)

        self.advance_retaliation(self.second, 100)
        self.assertEqual(self.npc.retaliate_queue, [])
        self.assertEqual(self.npc.target_index, self.second.slot_id)
        self.assertEqual(self.npc.action_delay, 102)

    def test_in_flight_retaliation_keeps_the_players_engagement(self):
        self.npc.target_index = self.second.slot_id
        self.npc.retaliate_queue = [(self.first.slot_id, 103)]
        self.first.cur_level = 1

        self.advance_retaliation(self.first, 100)
        self.advance_attack(self.first, 100)

        self.assertIn(self.npc.slot_id, self.first.combat.engaged_npcs)
        self.assertEqual(self.npc.target_index, self.second.slot_id)
        self.assertEqual(self.npc.retaliate_queue, [(self.first.slot_id, 103)])

    def test_escape_is_driven_by_the_player_that_triggered_it(self):
        self.defs.retreat_hp = self.npc.hp
        self.npc.retaliate_queue = [(self.second.slot_id, 100)]
        self.advance_retaliation(self.second, 100)
        self.assertTrue(self.npc.escaping)

        with patch.object(combat_nvp, "_npc_escape_step") as escape:
            self.advance_attack(self.first, 100)
            escape.assert_not_called()
            self.advance_attack(self.second, 100)
            escape.assert_called_once_with(
                self.server, self.second, self.second.combat, self.npc, 100, self.steps,
            )

        combat_nvp.disengage_on_logout(self.npc_world, self.first)
        self.assertTrue(self.npc.escaping)
        combat_nvp.disengage_on_logout(self.npc_world, self.second)
        self.assertFalse(self.npc.escaping)
        self.assertIsNone(self.npc.escape_target_index)
        self.assertEqual(self.npc.face_index, FACE_RESET)

    def test_login_and_other_players_logout_preserve_the_current_fight(self):
        self.npc.target_index = self.second.slot_id
        self.npc.face_index = self.second.slot_id
        self.npc.attacking_player = self.second.slot_id
        self.npc.aggressive_player = self.first.slot_id
        self.npc.retaliate_queue = [(1, 101), (2, 103)]

        newcomer = Player()
        newcomer.player_info_state = Mock()
        CombatSystem.init_session(SimpleNamespace(server=self.server), newcomer)
        self.assertEqual(self.npc.target_index, self.second.slot_id)

        combat_nvp.disengage_on_logout(self.npc_world, self.first)
        self.assertEqual(self.npc.target_index, self.second.slot_id)
        self.assertEqual(self.npc.attacking_player, self.second.slot_id)
        self.assertEqual(self.npc.face_index, self.second.slot_id)
        self.assertEqual(self.npc.aggressive_player, -1)
        self.assertEqual(self.npc.retaliate_queue, [(2, 103)])
        self.assertFalse(self.first.combat.engaged_npcs)

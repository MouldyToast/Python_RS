from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat import npc_targeting
from api.combat.encounter_targeting import EncounterTargeting
from api.combat.combat import CombatSystem
from api.combat.combat_commons.types import CombatState, FACE_RESET
from api.combat.combat_scripts import combat_nvp
from engine.game.npc_world import Npc


class NpcCombatOwnershipTest(unittest.TestCase):
    def setUp(self):
        self.npc = Npc(17, 42, None, 3200, 3200, 0, movement_locked=True)
        self.npc.cur_x, self.npc.cur_z = 3200, 3200
        self.npc.hp = self.npc.max_hp = 10
        self.npc_world = SimpleNamespace(npcs={17: self.npc}, collision=None)
        self.npc_world.get = self.npc_world.npcs.get
        self.server = SimpleNamespace(npc_world=self.npc_world)
        self.defs = SimpleNamespace(attackrate=4, retreat_hp=0, attack_range=1)
        self.npc_combat = SimpleNamespace(get=lambda _: self.defs)
        self.first = self.make_player(1)
        self.second = self.make_player(2)

    def make_player(self, index):
        state = CombatState()
        state.engage(self.npc)
        return SimpleNamespace(
            player_index=index, username=f"player{index}",
            cur_x=3200 + index, cur_z=3200, cur_level=0,
            combat=state,
            player_info_state=Mock(),
        )

    def advance_attack(self, player, tick):
        combat_nvp.npc_combat_tick(
            self.server, None, self.npc_combat, player, player.combat, tick,
        )

    def advance_retaliation(self, player, tick):
        npc_targeting.process_retaliates(
            self.server, self.npc_combat, player, player.combat, tick,
        )

    def test_encounter_replacement_cannot_inherit_attackers_or_reset_cooldown(self):
        npc = self.npc
        combat = CombatSystem.__new__(CombatSystem)
        combat.server = self.server
        combat.npc_combat = self.npc_combat
        self.npc_world.tick = 100
        players = [self.first, self.second]
        for player in players:
            player.hp = 30
            player.logged_in = True
        npc.targeting = EncounterTargeting(
            lambda npc: players, priority=lambda npc, player: player is players[0],
            retaliate=lambda npc, player: True,
        )
        npc.action_delay = 107
        self.assertTrue(npc.targeting.update(npc, combat.engage_npc))
        self.assertIs(npc.target_combat, self.first.combat.identity)
        players.reverse()
        self.assertTrue(npc.targeting.update(npc, combat.engage_npc))
        self.assertIs(npc.target_combat, self.second.combat.identity)
        self.assertEqual(npc.action_delay, 107)
        npc.targeting.attackers.add(self.second.combat.identity)
        replacement = self.make_player(2)
        replacement.hp = 30
        replacement.logged_in = True
        players[:] = [replacement]
        npc.targeting.priority = None
        self.assertFalse(npc.targeting.update(npc, combat.engage_npc))
        self.assertFalse(combat.engage_npc(npc, replacement))
        self.assertIsNone(npc.target_index)
        npc.crawling = True
        npc.last_step_tick = 100
        npc.attack_effect = object()
        npc.respawn()
        self.assertIsNone(npc.targeting)
        self.assertIsNone(npc.attack_effect)
        self.assertFalse(npc.crawling)
        self.assertLess(npc.last_step_tick, 99)

    def test_only_actual_target_can_drive_the_npc_swing(self):
        self.npc.target_index = self.second.player_index

        with patch.object(combat_nvp, "_npc_swing") as swing:
            self.advance_attack(self.first, 100)
            swing.assert_not_called()
            self.advance_attack(self.second, 100)
            swing.assert_called_once_with(
                None, self.second, self.second.combat, self.npc, self.defs, 100,
            )

        self.assertNotIn(self.npc.index, self.first.combat.engaged_npcs)

    def test_processing_a_non_target_preserves_another_players_due_retaliation(self):
        self.npc.retaliate_queue = [(self.second.combat.identity, 100)]

        self.advance_retaliation(self.first, 100)
        self.advance_attack(self.first, 100)
        self.assertEqual(self.npc.retaliate_queue, [(self.second.combat.identity, 100)])
        self.assertNotIn(self.npc.index, self.first.combat.engaged_npcs)

        self.advance_retaliation(self.second, 100)
        self.assertEqual(self.npc.retaliate_queue, [])
        self.assertEqual(self.npc.target_index, self.second.player_index)
        self.assertEqual(self.npc.action_delay, 102)

    def test_in_flight_retaliation_keeps_the_players_engagement(self):
        self.npc.target_index = self.second.player_index
        self.npc.retaliate_queue = [(self.first.combat.identity, 103)]
        self.first.cur_level = 1

        self.advance_retaliation(self.first, 100)
        self.advance_attack(self.first, 100)

        self.assertIn(self.npc.index, self.first.combat.engaged_npcs)
        self.assertEqual(self.npc.target_index, self.second.player_index)
        self.assertEqual(self.npc.retaliate_queue, [(self.first.combat.identity, 103)])

    def test_losing_current_target_preserves_second_in_flight_retaliation(self):
        player, npc = self.first, self.npc
        npc.target_index = player.player_index
        npc.target_combat = player.combat.identity
        player.combat.queue_npc_retaliation(npc, player.player_index, 100, delay=3)
        player.cur_level = 1
        self.advance_attack(player, 101)
        self.assertIsNone(npc.target_index)
        self.assertIn(npc.index, player.combat.engaged_npcs)
        player.cur_level = 0
        self.advance_retaliation(player, 102)
        self.assertIsNone(npc.target_index)
        self.advance_retaliation(player, 103)
        self.assertIs(npc.target_combat, player.combat.identity)
        self.assertEqual(npc.action_delay, 105)
        self.assertFalse(npc.retaliate_queue)

    def test_late_disengagement_cannot_drop_replacement_in_same_slot(self):
        player = self.first
        fresh = Npc(self.npc.index, 42, None, 3200, 3200, 0)
        fresh.hp = fresh.max_hp = 10
        self.npc_world.npcs[fresh.index] = fresh
        player.combat.queue_npc_retaliation(fresh, player.player_index, 100)
        npc_targeting.disengage(player.combat, self.npc)
        self.advance_retaliation(player, 101)
        self.assertIs(fresh.target_combat, player.combat.identity)
        self.assertFalse(fresh.retaliate_queue)

    def test_dark_lure_routes_large_npc_to_an_adjacent_edge_from_each_diagonal(self):
        self.npc.defn = SimpleNamespace(size=3)
        x, z = self.first.cur_x, self.first.cur_z
        for dx, dz, end_x, end_z in ((-5, 4, -2, 1), (4, 4, 0, 1), (4, -5, 1, -2),
                                     (-5, -5, -2, -3), (-5, -4, -3, -2)):
            with self.subTest(dx=dx, dz=dz):
                self.npc.cur_x, self.npc.cur_z = x + dx, z + dz
                self.npc.route_to_player(self.first)
                self.assertEqual(self.npc.route_destination, (x + end_x, z + end_z))

    def test_dark_lure_suppresses_low_hp_retreat_until_expiry_but_preserves_the_leash(self):
        self.defs.retreat_hp = self.npc.hp
        self.npc.dark_lure_until = 202
        for tick, distance, escapes in ((100, 20, True), (201, 1, False), (202, 1, True)):
            with self.subTest(tick=tick):
                self.npc.target_index = None
                self.npc.escaping = False
                self.first.cur_x = self.npc.spawn_x + distance
                self.npc.retaliate_queue = [(self.first.combat.identity, tick)]
                self.advance_retaliation(self.first, tick)
                self.assertEqual(self.npc.escaping, escapes)
                self.assertEqual(self.npc.target_index, None if escapes else 1)

    def test_escape_is_driven_by_the_player_that_triggered_it(self):
        self.defs.retreat_hp = self.npc.hp
        self.npc.retaliate_queue = [(self.second.combat.identity, 100)]
        self.advance_retaliation(self.second, 100)
        self.assertTrue(self.npc.escaping)

        with patch.object(combat_nvp, "_npc_escape_step") as escape:
            self.advance_attack(self.first, 100)
            escape.assert_not_called()
            self.advance_attack(self.second, 100)
            escape.assert_called_once_with(
                self.server, self.second, self.second.combat, self.npc, 100,
            )

        npc_targeting.disengage_on_logout(self.npc_world, self.first)
        self.assertTrue(self.npc.escaping)
        npc_targeting.disengage_on_logout(self.npc_world, self.second)
        self.assertFalse(self.npc.escaping)
        self.assertIsNone(self.npc.escape_target_index)
        self.assertEqual(self.npc.face_index, FACE_RESET)

    def test_login_and_other_players_logout_preserve_the_current_fight(self):
        self.npc.target_index = self.second.player_index
        self.npc.face_index = self.second.player_index
        self.npc.attacking_player = self.second.player_index
        self.npc.aggressive_player = self.first.player_index
        self.npc.retaliate_queue = [(self.first.combat.identity, 101), (self.second.combat.identity, 103)]

        newcomer = SimpleNamespace(invs={}, player_info_state=Mock())
        CombatSystem.init_session(SimpleNamespace(server=self.server), newcomer)
        self.assertEqual(self.npc.target_index, self.second.player_index)

        npc_targeting.disengage_on_logout(self.npc_world, self.first)
        self.assertEqual(self.npc.target_index, self.second.player_index)
        self.assertEqual(self.npc.attacking_player, self.second.player_index)
        self.assertEqual(self.npc.face_index, self.second.player_index)
        self.assertEqual(self.npc.aggressive_player, -1)
        self.assertEqual(self.npc.retaliate_queue, [(self.second.combat.identity, 103)])
        self.assertFalse(self.first.combat.engaged_npcs)

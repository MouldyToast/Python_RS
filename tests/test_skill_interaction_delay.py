from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.combat.combat_commons.types import CombatState
from api.skills.skill_registry import SkillRegistry
from api.stats.stats import init_stats
from content.skills.farming.farming import FarmingPlugin, FarmSpot
from content.skills.hunter.hunter import HunterPlugin, _Trap
from content.skills.runecrafting.runecrafting import RunecraftingPlugin
from content.skills.thieving.thieving import ThievingPickpocketPlugin
from engine.game.inv import inv_count
from engine.interact.interaction_ops import start_npc_op
from engine.interact.interaction_processor import process_interaction
from engine.interact.interaction_state import InteractionState
from tests.bank_fixture import BankTestCase
from tests.fixtures import entity_definitions


class SkillInteractionDelayTests(BankTestCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch("engine.game.inv._STACKABLE", {556, 561}))
        self.server.skill_registry = SkillRegistry()
        self.server.tick = 100
        self.player.combat = CombatState()
        self.player.stats = init_stats()
        self.player.prev_x, self.player.prev_z = self.player.cur_x, self.player.cur_z
        self.player.player_info_state = Mock()
        self.map_loader = Mock(find_path=Mock(return_value=[]))

    def tick(self, tick):
        self.server.tick = tick
        process_interaction(self.player, self.map_loader, self.bus, tick)

    def click_altar(self, product=556):
        plugin = RunecraftingPlugin()
        plugin.startup(self.bus, self.server)
        altar = next(row for row in plugin._nodes.values() if row.product_id == product)
        self.player.interaction = InteractionState(
            "loc", 1, "loc_op1_text", hash("craft-rune"), {"info": {"id": altar.altar_id}},
            target_x=self.player.cur_x + 1, target_z=self.player.cur_z)
        self.backpack[0] = (7936, 1)
        return plugin

    def test_foreign_deadline_cannot_bypass_altar_level(self):
        plugin = self.click_altar(561)
        self.player.combat.action_delay = 101
        with patch("content.skills.runecrafting.runecrafting.mes") as message:
            self.tick(100)
            self.tick(101)
        message.assert_called_once()
        self.assertIn("level", message.call_args.args[1])
        self.assertEqual(self.backpack[0], (7936, 1))
        self.assertEqual(self.player.stats[plugin.STAT][1], 0)
        self.assertEqual(self.player.combat.action_delay, 101)
        self.assertIsNone(self.player.interaction)

    def test_altar_starts_after_cooldown_then_pays_one_live_batch(self):
        plugin = self.click_altar()
        self.player.combat.action_delay = 102
        animate = self.player.player_info_state.set_sequence
        self.tick(100)
        self.tick(101)
        animate.assert_not_called()
        self.tick(102)
        self.assertEqual(self.player.combat.action_delay, 105)
        self.tick(103)
        self.backpack[1] = (1436, 1)
        self.tick(104)
        self.assertEqual(self.backpack[:2], [(7936, 1), (1436, 1)])
        self.tick(105)
        self.assertIsNone(self.player.interaction)
        self.backpack[1] = (1436, 1)
        self.tick(106)
        self.assertEqual(inv_count(self.backpack, 556), 2)
        self.assertEqual(self.backpack[1], (1436, 1))
        self.assertEqual(self.player.stats[plugin.STAT][1], 1000)
        animate.assert_called_once()

    def test_reclick_on_due_tick_gets_a_new_delay(self):
        self.click_altar()
        self.tick(100)
        old = self.player.interaction
        self.player.interaction = InteractionState(
            old.kind, old.op, old.bus_event, old.bus_key, old.bus_kwargs,
            target_x=old.target_x, target_z=old.target_z)
        self.tick(103)
        self.assertEqual(self.backpack[0], (7936, 1))
        self.assertEqual(self.player.combat.action_delay, 106)
        self.tick(106)
        self.assertEqual(inv_count(self.backpack, 556), 1)
        self.assertIsNone(self.player.interaction)

    def test_extended_clock_and_lost_essence(self):
        plugin = self.click_altar()
        self.tick(100)
        self.player.combat.action_delay += 2
        self.tick(103)
        self.assertEqual(self.backpack[0], (7936, 1))
        self.backpack[0] = None
        self.tick(105)
        self.assertIsNone(self.player.interaction)
        self.assertEqual(self.player.stats[plugin.STAT][1], 0)
        self.player.player_info_state.set_sequence.assert_called_once()

    def test_missed_cycle_restarts_and_cleared_clock_cannot_shorten_it(self):
        self.click_altar()
        self.tick(100)
        self.tick(104)
        self.assertEqual(self.player.combat.action_delay, 107)
        self.player.combat.action_delay = 105
        self.tick(105)
        self.assertEqual(self.backpack[0], (7936, 1))
        self.tick(107)
        self.assertEqual(inv_count(self.backpack, 556), 1)
        self.assertEqual(self.player.player_info_state.set_sequence.call_count, 2)

    def pickpocket(self):
        self.server.entity_defs = entity_definitions()
        plugin = ThievingPickpocketPlugin()
        plugin.startup(self.bus, self.server)
        npc = SimpleNamespace(type_id=3106, index=1, spawn_generation=1, dead=False, level=0,
                              name="Man", size=1, cur_x=self.player.cur_x + 1, cur_z=self.player.cur_z)
        self.assertTrue(start_npc_op(self.player, npc, {1: npc}, self.bus, 3, "Pickpocket", {}))
        return plugin, npc

    def test_pickpocket_rechecks_generation_and_stun_on_due_pass(self):
        plugin, npc = self.pickpocket()
        with patch.object(plugin, "_success") as roll:
            self.tick(100)
            npc.spawn_generation += 1
            self.tick(101)
            self.assertIsNone(self.player.interaction)
            start_npc_op(self.player, npc, {1: npc}, self.bus, 3, "Pickpocket", {})
            self.tick(102)
            self.player.combat.thief_stun_until = 104
            self.tick(103)
            self.assertIsNone(self.player.interaction)
            roll.assert_not_called()
        self.assertEqual(self.player.player_info_state.set_sequence.call_count, 2)

    def test_replacement_during_start_survives_both_movement_passes(self):
        self.pickpocket()
        successor = InteractionState("loc", 1, "loc_op1", 7,
                                     target_x=self.player.cur_x + 1, target_z=self.player.cur_z)
        self.bus.subscribe("loc_op1", 7, lambda **kw: None)

        def replace(*_):
            self.player.interaction = successor
            self.player.combat.action_delay = 120

        self.player.player_info_state.set_sequence.side_effect = replace
        self.tick(100)
        self.assertIs(self.player.interaction, successor)
        self.assertEqual(self.player.combat.action_delay, 120)
        self.player.combat.action_delay = 101
        self.click_altar()
        self.tick(101)
        self.assertIs(self.player.interaction, successor)
        self.assertEqual(self.player.combat.action_delay, 120)
        self.tick(102)
        self.assertIsNone(self.player.interaction)

    def test_rake_repeats_immediately_and_stops_when_clear(self):
        farming = FarmingPlugin()
        farming.server = self.server
        farming._obj = {"RAKE": 5341, "WEEDS_ITEM": 6055}
        self.backpack[0] = (5341, 1)
        spot = FarmSpot(SimpleNamespace(key="patch"), v=1)
        farming.rng = Mock()
        farming.rng.randint.return_value = 0
        self.bus.subscribe("loc_op1", 1, lambda session, interaction, **_:
                           farming._rake(session, spot, interaction))
        self.player.interaction = InteractionState(
            "loc", 1, "loc_op1", 1, target_x=self.player.cur_x + 1, target_z=self.player.cur_z)
        self.tick(100)
        self.tick(103)
        self.assertEqual((spot.v, self.player.combat.action_delay), (2, 106))
        self.tick(105)
        self.assertEqual(inv_count(self.backpack, 6055), 1)
        self.tick(106)
        self.assertEqual(inv_count(self.backpack, 6055), 2)
        self.assertIsNone(self.player.interaction)

    def place_trap(self, hunter):
        kind = SimpleNamespace(item_id=10008, d=SimpleNamespace(player_anim=5212, take_synth=1))
        tile = self.player.cur_x + 1, self.player.cur_z
        trap = _Trap(self.player.username, "portable", kind, *tile, 0, 10, 0, [], [tile])
        trap.state = "collapsed"
        hunter._index_trap(trap)
        return trap

    def click_trap(self):
        hunter = HunterPlugin()
        hunter.server = self.server
        self.server.loc_world = Mock()
        trap = self.place_trap(hunter)
        self.bus.subscribe("loc_op1", 1, hunter._op_check)
        self.player.interaction = InteractionState(
            "loc", 1, "loc_op1", 1, {"info": dict(x=trap.x, z=trap.z)},
            target_x=trap.x, target_z=trap.z)
        return hunter, trap

    def test_trap_refusal_leaves_clock_free_and_does_not_resume(self):
        self.backpack[:] = [(385, 1)] * 28
        _, trap = self.click_trap()
        self.tick(100)
        self.assertIsNone(self.player.interaction)
        self.assertEqual(self.player.combat.action_delay, 0)
        self.backpack[0] = None
        self.tick(102)
        self.assertEqual(trap.state, "collapsed")
        self.assertIsNone(self.backpack[0])

    def test_trap_owner_is_rechecked_before_reward(self):
        _, trap = self.click_trap()
        self.tick(100)
        trap.owner = "another hunter"
        self.tick(self.player.combat.action_delay)
        self.assertIsNone(self.player.interaction)
        self.assertEqual(trap.state, "collapsed")
        self.assertEqual(inv_count(self.backpack, 10008), 0)

    def test_same_owner_trap_replacement_cannot_inherit_check(self):
        hunter, original = self.click_trap()
        self.tick(100)
        hunter._remove_trap(original)
        replacement = self.place_trap(hunter)
        self.tick(self.player.combat.action_delay)
        self.assertIsNone(self.player.interaction)
        self.assertEqual(replacement.state, "collapsed")
        self.assertEqual(inv_count(self.backpack, 10008), 0)

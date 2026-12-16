"""Dispatch combat through packet and programmatic paths in separate worlds."""
from tests.movement_fixture import session_player
from collections.abc import Set
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from api.combat.attack_registry import SpellAttackRegistry, WeaponRegistry
from api.combat.combat_commons import CombatState, Spellbook, VARBIT_AUTOCAST_SET, VARBIT_AUTOCAST_SPELL
from api.combat.combat_weapon.special_attack_registry import SpecialAttackRegistry
from api.combat.pvn_combat import PvNCombat
from api.death.npc_attack_validate_hook import Deny, NpcAttackValidateHook, NpcAttackValidateResult
from engine.events.event_bus import EventBus
from engine.game.npc_world import Npc, NpcWorld
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_ops import start_npc_attack
from engine.interact.interaction_processor import process_interaction
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from server.app.game_server_module import GameServerModule
from server.shared.loader.plugin_script_loader import PluginScriptLoader


class Hook:
    stops_approach = False

    def __init__(self):
        self.validate = Mock(return_value=NpcAttackValidateResult.PASS)


class PvNCombatScriptTest(TestCase):
    def world(self):
        scan = PluginClasspathScan("api.combat.combat_scripts")
        npc_world = NpcWorld()
        npc = Npc(3, 42, NS(name="target", size=1, ops={2: "Attack"}), 3204, 3200, 0)
        npc_world.npcs[3] = npc
        npc.hp = npc.max_hp = 20
        server = NS(npc_world=npc_world, combat_system=NS(
            equipment=NS(), npc_combat=Mock(), equip_ctx=None, burns=None),
            spell_attack_registry=SpellAttackRegistry(), weapon_registry=WeaponRegistry(),
            magic_spell_registry=NS(combat_spells=lambda: [self.spell],
                                    get_by_component=lambda component: self.spell,
                                    get_autocast_spell=lambda slot: self.spell),
            magic_rune_manager=Mock(can_cast_spell=Mock(return_value=True)),
            autocast_weapons=None)
        graph = GameServerModule.create_injector(server, scan)
        graph.add_set_binding(NpcAttackValidateHook, Hook)
        server.combat_system.equipment.special_attack_registry = graph.get(SpecialAttackRegistry)
        PluginScriptLoader.start(scan, graph, None)
        return graph

    def setUp(self):
        self.spell = NS(component=(218 << 16) | 1, obj=100, spellbook=Spellbook.Standard)
        graph = self.world()
        self.bus = graph.get(EventBus)
        self.combat = graph.get(PvNCombat)
        self.hook = next(iter(graph.get(Set[NpcAttackValidateHook])))
        self.npc = self.combat.npc_world.get(3)
        self.dispatcher = InteractionDispatcher(None, self.combat.npc_world)
        self.dispatcher.bus = self.bus
        self.player = session_player(username="test", cur_x=3200, cur_z=3200, prev_x=3200, prev_z=3200, cur_level=0,
                         slot_id=1, combat=CombatState(), player_info_state=Mock(),
                         worn=[None]*14, varps=Mock(get_varbit=lambda _: 0, get_varp=lambda _: 0),
                         interaction=None)
        self.enterContext(patch("api.player_output.ui_api.clear_pending_action"))
        self.enterContext(patch("api.combat.combat_scripts.pvn_combat_script.in_multiway", return_value=False))
        self.message = self.enterContext(patch("api.combat.combat_scripts.pvn_combat_script._msg"))
        self.spell_impl = Mock()
        self.combat.spell_attack_registry.add(100, self.spell_impl)

    def click(self, op=2):
        self.dispatcher._dispatch(self.player, "npc", op, dict(
            index=3, subop=0, component=self.spell.component), "OPNPC")

    def step(self, tick=100):
        process_interaction(self.player, Mock(), self.bus, tick)

    def test_melee_approach_then_operation_and_retaliation(self):
        with patch.object(self.combat, "attack_mode", return_value=("melee", 1)), \
                patch.object(self.combat, "swing", return_value=True) as swing:
            self.click()
            self.step()
            self.assertEqual(self.player.interaction.ap_range, -1)
            swing.assert_not_called()
            self.npc.cur_x = 3201
            self.step(101)
            swing.assert_called_once_with(self.player, self.npc, "melee", 101)
            self.assertTrue(start_npc_attack(self.player, self.npc, self.bus))
            self.step(102)
            self.assertEqual(swing.call_count, 2)

    def test_nonstandard_attack_honours_range_and_waits_for_delay(self):
        self.npc.defn.ops = {5: "Attack"}
        self.player.combat.action_delay = 102
        with patch.object(self.combat, "attack_mode", return_value=("ranged", 3)), \
                patch.object(self.combat, "swing", return_value=True) as swing:
            self.click(5)
            self.step()
            self.assertEqual(self.player.interaction.ap_range, 3)
            self.npc.cur_x = 3203
            self.step(101)
            swing.assert_not_called()
            self.step(102)
            swing.assert_called_once_with(self.player, self.npc, "ranged", 102)

    def test_specific_operation_and_component_take_precedence(self):
        handler = Mock()
        self.bus.subscribe_keyed("npc_op2", 42, handler)
        self.npc.cur_x = 3201
        self.click()
        self.step()
        handler.assert_called_once()
        self.bus.subscribe_keyed("npc_t_specific", EventBus.compose_long_key(42, self.spell.component), handler)
        self.click("t")
        self.assertEqual(handler.call_count, 2)
        self.hook.validate.assert_not_called()

    def test_spell_waits_for_range_and_casts_only_once(self):
        self.npc.cur_x = 3211
        self.click("t")
        self.step()
        self.combat.magic_rune_manager.can_cast_spell.assert_not_called()
        self.npc.cur_x = 3210
        self.step(101)
        self.step(102)
        self.combat.magic_rune_manager.can_cast_spell.assert_called_once_with(self.player, self.spell)
        self.spell_impl.attack.assert_called_once()
        self.assertIsNone(self.player.interaction)
        self.assertIsNone(self.player.combat.cast_spell)

    def test_spell_requirement_failure_precedes_attack_validation(self):
        self.combat.magic_rune_manager.can_cast_spell.return_value = False
        self.click("t")
        self.step()
        self.hook.validate.assert_not_called()
        self.spell_impl.attack.assert_not_called()
        self.assertIsNone(self.player.interaction)
        self.assertIsNone(self.player.route_request)
        self.assertTrue(self.player.route_destination.is_empty())

    def test_non_attackable_target_rejected_after_spell_check(self):
        self.npc.defn.ops = {1: "Talk-to"}
        self.click("t")
        self.step()
        self.message.assert_called_once()
        self.spell_impl.attack.assert_not_called()

    def test_single_combat_denial_and_explicit_bypass(self):
        self.npc.last_combat = 100
        self.npc.aggressive_player = 2
        self.click("t")
        self.step()
        self.spell_impl.attack.assert_not_called()
        self.hook.validate.return_value = NpcAttackValidateResult.BYPASS_SINGLE_WAY_PVN_RESTRICTION
        self.click("t")
        self.step(101)
        self.spell_impl.attack.assert_called_once()

    def test_stopping_hook_cancels_route(self):
        self.hook.stops_approach = True
        self.hook.validate.return_value = Deny("Denied")
        self.click()
        self.step()
        self.assertIsNone(self.player.interaction)
        self.assertIsNone(self.player.route_request)
        self.assertTrue(self.player.route_destination.is_empty())
        self.message.assert_called_once_with(self.player, "Denied")

    def test_autocast_keeps_interaction_and_checks_runes_only_when_due(self):
        self.player.worn[3] = (1, 1)
        self.player.varps.get_varbit = lambda key: int(key in (VARBIT_AUTOCAST_SET, VARBIT_AUTOCAST_SPELL))
        self.click()
        self.step()
        self.step(101)
        self.assertIsNotNone(self.player.interaction)
        self.spell_impl.attack.assert_called_once()
        self.combat.magic_rune_manager.can_cast_spell.assert_called_once()

    def test_logout_only_releases_references_in_own_world(self):
        other = self.world()
        foreign = other.get(PvNCombat).npc_world.get(3)
        foreign.aggressive_player = self.npc.aggressive_player = 1
        self.bus.publish_unbound("session_logout", session=self.player, players={})
        self.assertEqual(self.npc.aggressive_player, -1)
        self.assertEqual(foreign.aggressive_player, 1)
        self.assertIsNot(next(iter(other.get(Set[NpcAttackValidateHook]))), self.hook)

    def test_component_override_waits_for_line_of_sight(self):
        handler = Mock()
        self.bus.subscribe_keyed("npc_t", self.spell.component, handler)
        self.player._collision_ref = Mock()
        self.click("t")
        with patch("engine.interact.interaction_processor.LineValidator.has_line_of_sight", return_value=False):
            self.step()
            handler.assert_not_called()
        with patch("engine.interact.interaction_processor.LineValidator.has_line_of_sight", return_value=True):
            self.step(101)
        handler.assert_called_once()
        self.spell_impl.attack.assert_not_called()

    def test_reused_npc_slot_does_not_redirect_spell(self):
        self.click("t")
        self.combat.npc_world.npcs[3] = Mock()
        self.step()
        self.assertIsNone(self.player.interaction)
        self.combat.magic_rune_manager.can_cast_spell.assert_not_called()
        self.spell_impl.attack.assert_not_called()

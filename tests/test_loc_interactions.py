import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import Mock

from api.cache.cache_store import CacheStore
from api.parsers.entity_defs import _parse_config_dump
from api.parsers.sym_resolve import load_sym_names
from api.game_process.player.player_interaction_processor import PlayerInteractionProcessor
from api.player.events.interact.loc_events import (
    LocCategoryEvents, LocContentEvents, LocDefaultEvents, LocEvents, LocUnimplementedEvents,
)
from api.player.events.interact.player_interaction_events import (
    PlayerInteractionEvent, PlayerInteractionFinishedEvent,
)
from api.player.hook.player_loc_op_hook import PlayerLocOpHook
from api.player.interact.loc_interactions import LocInteractions
from api.player.player import Player
from api.script import loc_script_event_extensions as scripts
from engine.events.event_bus import EventBus
from engine.game.entity.pathing_entity import cancel_active_coroutine, resume_active_coroutine
from engine.game.interact.interaction import InteractionLocOp
from engine.game.interact.interaction_op import InteractionOp
from engine.game.loc.bound_loc_info import BoundLocInfo
from engine.game.loc.loc_info import LocInfo
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.interact.interactions import Interactions
from engine.interact.interaction_step import InteractionStep
from engine.interact.interaction_target import InteractionTarget
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from engine.routefinder.flag.collision_flag import BLOCK_PLAYERS
from engine.map.coord_grid import CoordGrid
from engine.map.map_loader import GameMapLoader
from engine.plugin.scripts.plugin_script import PluginScript
from engine.plugin.scripts.script_context import ScriptContext
from or_cache.codec.osrs.impl.object_server_codec import ObjectServerCodec
from or_cache.types.object_server_type import ObjectServerType
from server.shared.loader.plugin_script_loader import PluginScriptLoader
from tests.test_zone_player_map import world
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE
from web.cache_transport import validate_cache


def bound(definition):
    info = LocInfo.from_parts(CoordGrid.from_coords(3200, 3200), definition.id, 10, 1)
    return BoundLocInfo.from_type(info, definition)


class LocInteractionTests(TestCase):
    def setUp(self):
        self.graph = world()
        self.bus = self.graph.get(EventBus)
        self.base = ObjectServerType(100, width=2, force_approach_flags=0x1D,
                                     multi_varp=3, multi_var_bit=4, transforms=(101, 102), multi_default=103)
        self.middle = ObjectServerType(101, transforms=(102,), actions={1: "Open"})
        self.visible = ObjectServerType(102, width=6, length=5, content_group=21, category=22,
                                        actions={2: "Search", 3: "HiDdEn", 4: "  "})
        self.types = {t.id: t for t in (self.base, self.middle, self.visible, ObjectServerType(103))}
        self.graph.get(GameMapLoader).get_loc_type.side_effect = self.types.get
        self.loc = bound(self.base)
        store = VarbitStore()
        store.varp_ids = {3}
        store.defs[4] = (2, 3, 4)
        self.player = Player(varps=PlayerVarps(store))
        self.intent = InteractionLocOp(InteractionOp.Op1, self.loc, True, True)

    def test_world_custom_fields_do_not_replace_packed_category_actions_or_geometry(self):
        data = b"\x3d\x01\xf1\x1eSearch\0\x0e\x04\x45\x1b\x00"
        override = ObjectServerType(1, category=66, content_group=0, desc="Crate")
        ordinary = ObjectServerCodec().decode(1, data)
        custom = ObjectServerCodec({1: override}).decode(1, data)
        self.assertEqual((ordinary.content_group, ordinary.desc), (-1, ""))
        self.assertEqual((custom.content_group, custom.desc), (0, "Crate"))
        self.assertEqual((custom.category, custom.width, custom.force_approach_flags), (497, 4, 27))
        self.assertEqual(custom.actions, {1: "Search"})
        self.assertEqual(ObjectServerCodec().decode(2, b"\0").category, -1)

    def test_selector_priority_missing_targets_and_id_width(self):
        service = self.graph.get(LocInteractions)
        varps = self.player.varps

        def selected():
            vis = service.multi_loc(self.loc, self.base, varps)
            return vis.id if vis else None

        varps.set_varbit(4, 1)
        self.assertEqual(selected(), 101)
        varps.set_varp(3, -1)
        self.assertEqual(selected(), 103)
        self.base.multi_varp = 99
        varps.set_varp(99, 1)
        self.assertEqual(selected(), 101)  # missing varp definition, no varbit fallback
        self.base.multi_varp = 0
        self.assertEqual(selected(), 102)
        self.base.multi_var_bit = 999
        self.assertEqual(selected(), 101)
        self.base.transforms = (0x10066,)
        self.assertEqual(selected(), 102)
        self.base.transforms = (-1,)
        self.assertIsNone(selected())
        self.types[65535] = ObjectServerType(65535)
        self.assertEqual(selected(), 65535)
        self.base.transforms = (200,)
        self.assertIsNone(selected())
        self.base.actions[1] = "Open"
        self.assertTrue(service.has_op(self.loc, self.base, varps, InteractionOp.Op1))
        self.base.transforms = ()
        self.base.multi_default = 0x10066
        self.assertIsNone(selected())
        self.types[0x10066] = ObjectServerType(0x10066)
        self.assertEqual(selected(), 0x10066)

    def test_rotated_approach_uses_nearest_tile_and_defers_static_ops_on_movement(self):
        processor = self.graph.get(PlayerInteractionProcessor)
        flags = self.graph.get(CollisionFlagMap)
        flags.allocate_if_absent(*self.loc.coords)
        player, intent = self.player, self.intent
        # The 2 by 1 base is rotated into a 1 by 2 footprint.
        player.coords = self.loc.coords.translate_z(4)
        intent.ap_range = 3
        self.assertIs(processor.pre_movement_step(player, intent), InteractionStep.TriggerScriptAp)
        flags.add(3200, 3202, 0, BLOCK_PLAYERS)
        self.assertIs(processor.pre_movement_step(player, intent), InteractionStep.Continue)
        player.coords = self.loc.coords.translate_z(2)
        player.coords = player.coords.translate_level(1)
        self.assertFalse(processor.is_within_ap_range(player, intent))
        player.coords = self.loc.coords
        player.last_movement = player.processed_map_clock = 5
        self.assertIs(processor.post_movement_step(player, intent), InteractionStep.TriggerScriptAp)
        player.processed_map_clock += 1
        self.assertIs(processor.post_movement_step(player, intent), InteractionStep.TriggerScriptOp)
        intent.has_ap_trigger = intent.has_op_trigger = False
        self.assertIs(processor.post_movement_step(player, intent), InteractionStep.TriggerEngineAp)
        intent.ap_range = -1
        self.assertIs(processor.post_movement_step(player, intent), InteractionStep.TriggerEngineOp)
        self.assertIs(processor.pre_movement_step(player, intent), InteractionStep.Continue)

    def test_pathing_operation_precedes_approach_even_after_moving(self):
        target = InteractionTarget.Pathing
        self.assertIs(Interactions.early_step(target, True, True, True, True), InteractionStep.TriggerScriptOp)
        self.assertIs(Interactions.late_step(target, True, True, True, True, True), InteractionStep.TriggerScriptOp)
        self.assertIs(Interactions.early_step(target, False, True, False, False), InteractionStep.TriggerEngineOp)

    def test_protected_range_request_marks_only_the_active_interaction_on_a_miss(self):
        player = self.player
        player.interaction = self.intent
        player.coords = self.loc.coords.translate_z(7)
        results = []

        def approach(access, event):
            results.append(access.is_within_ap_range(self.loc, 5))

        scripts.on_ap_loc1(self.graph.get(ScriptContext), self.base, approach)
        processor = self.graph.get(PlayerInteractionProcessor)
        processor.trigger_ap(player, self.intent)
        self.assertEqual(results, [False])
        self.assertEqual((self.intent.ap_range, self.intent.ap_range_called), (5, True))
        player.coords = player.coords.translate_z(-1)
        self.intent.ap_range_called = False
        processor.trigger_ap(player, self.intent)
        self.assertEqual(results, [False, True])
        self.assertFalse(self.intent.ap_range_called)

    def test_validation_uses_one_transform_and_retains_base_reach(self):
        service = self.graph.get(LocInteractions)
        processor = self.graph.get(PlayerInteractionProcessor)
        varps = self.player.varps
        self.assertTrue(service.has_op(self.loc, self.base, varps, InteractionOp.Op1))
        self.assertFalse(service.has_op(self.loc, self.base, varps, InteractionOp.Op2))
        varps.set_varp(3, 1)
        self.assertEqual([op.slot for op in InteractionOp if service.has_op(self.loc, self.base, varps, op)], [2])
        vis = service.multi_loc(self.loc, self.base, varps)
        self.assertEqual((vis.id, vis.angle_id, vis.shape_id, vis.layer), (102, 1, 10, self.loc.layer))
        self.assertEqual((vis.bounds(), vis.force_approach_flags), (self.loc.bounds(), 0x1D))
        self.player.coords = self.loc.coords.translate(3, 3)
        self.assertTrue(service.bound_validator.collides(self.player.avatar, bound(self.visible)))
        self.assertFalse(processor.is_within_op_range(self.player, self.intent))
        self.player.coords = self.loc.coords
        self.assertTrue(processor.is_within_op_range(self.player, self.intent))
        self.assertIs(self.intent.target, self.loc)

    def test_interact_retains_base_and_checks_one_visual_transform_before_walking(self):
        service = self.graph.get(LocInteractions)
        self.bus.subscribe_suspend(LocEvents.Op1, 102, self.fail)
        self.bus.subscribe_suspend(LocEvents.Ap1, 101, self.fail)
        validator = service.bound_validator
        calls = []
        validator.collides = Mock(side_effect=lambda src, loc: calls.append(("overlap", src, loc.id)) or False)
        validator.touches = Mock(side_effect=lambda src, loc: calls.append(("touch", src, loc.id)) or False)
        service.interact(self.player, self.loc, InteractionOp.Op1)
        interaction = self.player.interaction
        self.assertIs(interaction.target, self.loc)
        self.assertTrue(interaction.has_op_trigger)
        self.assertTrue(interaction.has_ap_trigger)
        self.assertEqual(calls, [("overlap", self.player.avatar, 101), ("touch", self.player.avatar, 101)])
        self.assertEqual(self.player.route_destination.to_list(), [self.loc.coords])
        self.player.abort_route()
        validator.collides.side_effect = None
        validator.collides.return_value = True
        service.interact(self.player, self.loc, InteractionOp.Op2, self.base)
        validator.touches.assert_called_once()
        self.assertFalse(self.player.interaction.has_op_trigger)
        self.assertFalse(self.player.interaction.has_ap_trigger)
        self.assertTrue(self.player.route_destination.is_empty())

    def test_deepest_first_and_each_fallback_for_all_slots(self):
        service = self.graph.get(LocInteractions)
        for op in InteractionOp:
            for kind, trigger in (("Op", service.op_trigger), ("Ap", service.ap_trigger)):
                slot = f"{kind}{op.slot}"
                choices = [(LocEvents, 102), (LocContentEvents, 21), (LocCategoryEvents, 22)]
                if kind == "Op":
                    choices += [(LocUnimplementedEvents, 102), (LocDefaultEvents, -1)]
                else:
                    choices += [(LocDefaultEvents, 102)]
                self.bus.subscribe_suspend(getattr(LocEvents, slot), 100, self.fail)
                self.assertEqual(trigger(self.player, self.loc, op).vis.id, 100)
                self.bus.subscribe_suspend(getattr(LocEvents, slot), 101, self.fail)
                self.assertEqual(trigger(self.player, self.loc, op).vis.id, 101)
                for group, key in reversed(choices):
                    cls = getattr(group, slot)
                    self.bus.subscribe_suspend(cls, key, self.fail)
                    event = trigger(self.player, self.loc, op)
                    self.assertIsInstance(event, cls)
                    self.assertIs(event.loc, self.loc)
                    self.assertIs(event.type, self.visible)
                    self.assertEqual(event.vis.id, 102)

    def test_script_registration_keys_for_all_ordinary_extensions(self):
        context = self.graph.get(ScriptContext)
        for op in InteractionOp:
            for prefix, group, kind, arg, expected in (
                ("on_op_loc", LocEvents, "Op", self.visible, 102),
                ("on_ap_loc", LocEvents, "Ap", self.visible, 102),
                ("on_op_loc_category", LocCategoryEvents, "Op", 22, 22),
                ("on_op_content_loc", LocContentEvents, "Op", 21, 21),
                ("on_ap_content_loc", LocContentEvents, "Ap", 21, 21),
            ):
                getattr(scripts, f"{prefix}{op.slot}")(context, arg, self.fail)
                self.assertTrue(self.bus.contains(getattr(group, f"{kind}{op.slot}"), expected))
        self.assertEqual(len(self.bus.suspend), 25)

    def test_negative_category_only_for_approach_and_negative_content_for_both(self):
        service = self.graph.get(LocInteractions)
        self.visible.category = self.visible.content_group = -1
        self.bus.subscribe_suspend(LocCategoryEvents.Op1, -1, self.fail)
        self.bus.subscribe_suspend(LocCategoryEvents.Ap1, -1, self.fail)
        args = self.player, self.loc, InteractionOp.Op1
        self.assertFalse(service.has_op_trigger(*args))
        self.assertTrue(service.has_ap_trigger(*args))
        self.bus.subscribe_suspend(LocContentEvents.Op1, -1, self.fail)
        self.bus.subscribe_suspend(LocContentEvents.Ap1, -1, self.fail)
        self.assertIsInstance(service.op_trigger(*args), LocContentEvents.Op1)
        self.assertIsInstance(service.ap_trigger(*args), LocContentEvents.Ap1)
        self.visible.transforms = (100,)
        with self.assertRaisesRegex(ValueError, "Cyclic multiloc"):
            service.op_trigger(*args)

    def test_claiming_hook_short_circuits_and_suspends_without_normal_observers(self):
        calls = []

        class Hook:
            def claims(self, player, loc, op):
                return True

            def op(self, access, loc, op):
                calls.append((access.player, loc, op))
                yield from access.coroutine.pause(int)
                calls.append("resumed")

        class Second(Hook):
            def claims(self, player, loc, op):
                raise AssertionError("later hook evaluated")

        for hook in (Hook, Second):
            self.graph.add_set_binding(PlayerLocOpHook, hook)
        service = self.graph.get(LocInteractions)
        self.assertTrue(service.has_op_trigger(self.player, self.loc, InteractionOp.Op1))
        self.bus.subscribe_suspend(LocEvents.Op1, 102, self.fail)
        self.bus.subscribe_unbound(PlayerInteractionEvent, self.fail)
        processor = self.graph.get(PlayerInteractionProcessor)
        processor.trigger_op(self.player, self.intent)
        self.assertEqual(calls, [(self.player, self.loc, InteractionOp.Op1)])
        resume_active_coroutine(self.player, 7)
        self.assertEqual(calls[-1], "resumed")
        self.assertIsNone(self.player.active_coroutine)

    def test_script_loader_observation_interrupt_unload_and_independent_world(self):
        calls = []

        class Script(PluginScript):
            def startup(self, context):
                scripts.on_op_loc1(context, 100, self.handle)
                scripts.on_ap_content_loc1(context, 21, self.handle)

            def handle(self, access, event):
                calls.append(event.vis.id)
                yield from access.coroutine.pause(int)

        scan = SimpleNamespace(implementations=lambda base: (Script,))
        PluginScriptLoader.start(scan, self.graph, None)
        other = world()
        other.get(GameMapLoader).get_loc_type.side_effect = self.types.get
        self.assertFalse(other.get(LocInteractions).has_op_trigger(self.player, self.loc, self.intent.op))
        with self.assertRaisesRegex(ValueError, "already registered"):
            scripts.on_op_loc1(self.graph.get(ScriptContext), self.base, self.fail)
        processor = self.graph.get(PlayerInteractionProcessor)
        self.bus.subscribe_unbound(PlayerInteractionEvent, calls.append)
        self.bus.subscribe_unbound(PlayerInteractionFinishedEvent, calls.append)
        processor.trigger_ap(self.player, self.intent)
        resume_active_coroutine(self.player, 1)
        self.assertEqual(calls, [102])  # approach with a following op is unobserved
        processor.trigger_op(self.player, self.intent)
        started = calls[1]
        self.assertEqual((started.target.loc.id, started.action.slot, calls[2]), (102, 1, 100))
        cancel_active_coroutine(self.player)
        self.assertEqual(calls[-1], PlayerInteractionFinishedEvent(self.player, started, False))
        self.intent.has_op_trigger = False
        processor.trigger_ap(self.player, self.intent)
        resume_active_coroutine(self.player, 1)
        self.assertTrue(calls[-1].completed)
        self.assertIs(calls[-1].started, calls[-3])
        self.assertEqual(self.bus.remove_by_loader(sys.modules[__name__]), 2)
        count = len(calls)
        processor.trigger_op(self.player, self.intent)
        processor.trigger_ap(self.player, self.intent)
        self.assertEqual(len(calls), count)

    @skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_2796_cache_categories_and_princequest_gate(self):
        cache = CacheStore(TEST_CACHE)
        self.addCleanup(cache.close)
        validate_cache(cache)
        loader = GameMapLoader(cache)
        service = LocInteractions(self.graph.get(LocInteractions).bound_validator, self.bus, set(), loader)
        self.assertEqual(loader.get_loc_type(1).category, 497)
        self.assertEqual(loader.get_loc_type(2).force_approach_flags, 0x1B)
        self.assertEqual(loader.get_loc_type(5002).actions, {1: "Cross"})
        self.assertEqual(loader.get_loc_type(29228).category, 206)
        self.assertEqual(tuple(map(len, loader.scenery_selectors)), (2333, 20))
        dumps = Path(__file__).resolve().parents[1] / "data/osrs-dumps"
        categories = load_sym_names(dumps, "category.sym")
        definitions = _parse_config_dump(dumps / "config/dump.loc")
        self.assertEqual(len(definitions), 63934)
        for loc_id, record in definitions.items():
            packed = loader.get_loc_type(loc_id)
            self.assertEqual(packed.id, loc_id)
            category = categories[record.category] if record.category else -1
            self.assertEqual(packed.category, category, loc_id)
            self.assertEqual(packed.content_group, -1, loc_id)
            ops = {i: text for i, text in record.ops.items() if text.casefold() != "hidden"}
            self.assertEqual(packed.actions, ops, loc_id)
        self.player.varps = PlayerVarps(VarbitStore(cache))
        for base, expected in ((44598, (44052, 44050)), (44599, (44053, 44051))):
            definition = loader.get_loc_type(base)
            self.assertEqual((definition.multi_varp, len(definition.transforms)), (273, 100))
            for value, visible in zip((99, 100), expected):
                self.player.varps.set_varp(273, value)
                loc = bound(definition)
                self.assertEqual(service.multi_loc(loc, definition, self.player.varps).id, visible)
                self.assertEqual(service.has_op(loc, definition, self.player.varps, InteractionOp.Op4), value == 99)

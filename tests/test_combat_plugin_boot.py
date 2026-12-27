from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

from api.combat.combat_commons.types import CombatState
from api.combat.death.npc_death import process_deaths
from api.combat.death.npc_death_hooks import NpcDeathHooks, NpcDeathDropHook
from api.npc.drop_roll import DropTableRegistry
from content.drops import loot_delivery
from engine.events.event_bus import EventBus
from engine.events.plugin_scan import PluginScan


class DiscoveryTests(unittest.TestCase):
    def test_construct_all_before_start_and_preserve_keyed_precedence(self):
        with TemporaryDirectory() as tmp, patch.object(sys, "path", [tmp, *sys.path]):
            root = "fixture_ordered_plugins"
            package = Path(tmp, root)
            package.mkdir()
            (package / "__init__.py").write_text("""
from engine.events.event_bus import PluginScript

class First(PluginScript):
    def startup(self, bus, server):
        bus.subscribe("loc_op1", 7, lambda: server.append("first"))

class Second(PluginScript):
    broken = True

    def __init__(self):
        if self.broken:
            raise RuntimeError("constructor")

    def startup(self, bus, server):
        bus.subscribe_if_absent("loc_op1", 7, lambda: server.append("fallback"))
        def wrap(previous):
            server.append("wrapper")
            previous()
        bus.wrap("loc_op1", 7, wrap)
""")
            self.addCleanup(sys.modules.pop, root, None)
            scan = PluginScan(root)
            bus = EventBus()
            calls = []
            with self.assertRaisesRegex(RuntimeError, "constructor"):
                scan.start(bus, calls)
            self.assertEqual(bus.stats(), (0, 0))
            sys.modules[root].Second.broken = False
            self.assertEqual(scan.start(bus, calls), 2)
            with self.assertRaisesRegex(ValueError, "already registered"):
                scan.start(bus, calls)
            self.assertTrue(bus.publish("loc_op1", 7))
            self.assertEqual(calls, ["wrapper", "first"])

    def test_shared_scan_namespace_abstract_alias_and_failure(self):
        with TemporaryDirectory() as tmp, patch.object(sys, "path", [tmp, *sys.path]):
            roots = ("fixture_api", "fixture_content")
            for root in roots:
                folder = Path(tmp, root, "nested")
                folder.mkdir(parents=True)
                (folder / "integration").mkdir()
                (folder / "integration" / "ignore.py").write_text("raise AssertionError")
                (folder / "example.py").write_text("""
from engine.events.event_bus import PluginScript
from engine.events.plugin_scan import PluginModule
class Abstract(PluginScript):
    pass
class Module(PluginModule):
    def bind(self, server):
        server.append(__name__)
class Script(Abstract):
    def startup(self, bus, server):
        if len(server) != 2:
            raise ValueError("missing bindings")
        bus.subscribe_unbound("probe", lambda: server.append(__name__))
Alias = Script
""")
                for suffix in ("", ".nested", ".nested.example"):
                    self.addCleanup(sys.modules.pop, root + suffix, None)
            scan = PluginScan(roots)
            bus = EventBus()
            with self.assertRaisesRegex(ValueError, "missing bindings"):
                scan.start(bus, [])
            server = []
            scan.bind(server)
            self.assertEqual(scan.start(bus, server), 2)
            bus.publish_unbound("probe")
            self.assertEqual(server, [r + ".nested.example" for r in roots] * 2)


class CombatBootTests(unittest.TestCase):
    def setUp(self):
        self.order = []
        self.server = NS(bus=EventBus(), tick=100, npc_death_hooks=NpcDeathHooks(),
                         drop_table_registry=DropTableRegistry(), npc_world=Mock())
        PluginScan(("content.drops", "content.skills.magic")).bind(self.server)
        self.server.npc_world.despawn.side_effect = lambda *_: self.order.append("despawn")
        self.server.bus.subscribe_unbound("npc_death", lambda **kw: self.order.append("death"))
        self.ground = self.enterContext(patch.object(loot_delivery, "get_ground_objs")).return_value
        self.ground.add.side_effect = lambda *_, **kw: self.order.append("loot")
        self.hero = NS(username="hero", cur_x=10, cur_z=10, cur_level=0, combat=CombatState())
        self.npc = NS(type_id=42, name="target", cur_x=11, cur_z=12, level=0, size=1)
        self.defs = NS(respawn_ticks=5, drops_always=None, drops_weighted=None, drop_obj=526)

    def kill(self):
        self.hero.logged_in = True
        self.npc.index = 1
        self.npc.killer_ref = lambda: self.hero
        self.server.npc_world.get.return_value = self.npc
        process_deaths(self.server, {42: self.defs}, [self.hero], [self.npc])
        self.assertIsNone(self.npc.killer_ref)

    def test_loot_before_despawn_and_event_no_fallback_on_miss(self):
        self.kill()
        self.ground.add.assert_called_once_with(526, 1, 11, 12, level=0, area=None, tick=100,
                                                despawn_ticks=200, reveal_after=100, recipients={"hero"})
        self.assertEqual(self.order, ["loot", "despawn", "death"])
        self.server.drop_table_registry.tables[42] = {"always": []}
        self.kill()
        self.assertEqual(self.ground.add.call_count, 1)
        self.assertIsNone(DropTableRegistry().roll(42))
        self.npc.drops_loot = False
        self.server.drop_table_registry.tables.clear()
        self.kill()
        self.assertEqual(self.ground.add.call_count, 1)

    def test_extra_loot_pet_and_consumption(self):
        pet = next(iter(loot_delivery.BY_ITEM_ID))
        hooks = self.server.npc_death_hooks
        hooks.extra_drops.append(NS(drops=lambda *_: [(pet, 1), (995, 7)]))

        class Bones(NpcDeathDropHook):
            def try_consume(self, context):
                return context.drop_type == 526

        hooks.drop_hooks.append(Bones())
        with patch.object(loot_delivery, "award_pet_item", return_value="inventory") as award:
            self.kill()
            award.assert_called_once_with(self.hero, self.server, pet)
        self.ground.add.assert_called_once_with(995, 7, 11, 12, level=0, area=None, tick=100,
                                                despawn_ticks=200, reveal_after=100, recipients={"hero"})

    def test_suppression_and_priority(self):
        hooks = self.server.npc_death_hooks
        hooks.drop_hooks.append(NS(suppresses_drop_table=lambda _: True))
        hooks.extra_drops.append(Mock())
        for priority in (1, 9):
            hooks.add_kill_hook(NS(priority=priority, on_kill=lambda _, p=priority: self.order.append(p)))
        self.kill()
        self.assertEqual(self.order, [9, 1, "despawn", "death"])
        hooks.extra_drops[0].drops.assert_not_called()

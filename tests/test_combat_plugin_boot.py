"""Exercise module discovery through the same death and energy paths as GameServer."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.combat.death.npc_death import process_deaths
from api.combat.death.npc_death_hooks import NpcDeathHooks
from api.death.npc_death_drop_hook import NpcDeathDropHook
from api.death.npc_death_kill_hook import NpcDeathKillHook
from api.death.npc_drop_receive_hook import NpcDropReceiveHook
from api.drop_table_plugin.npc_kill_extra_drops import NpcKillExtraDrops
from api.npc.drop_roll import DropTableRegistry
from content.drops import loot_delivery
from content.pets.pet_defs import BY_ITEM_ID
from content.skills.magic import magic, death_charge
from engine.events.event_bus import EventBus
from engine.game.obj_type_decoder import ObjTypeData
from engine.module.injector import Injector
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from server.app.game_server_module import GameServerModule
from server.shared.loader.plugin_module_loader import PluginModuleLoader
from server.shared.loader.plugin_script_loader import PluginScriptLoader


class DiscoveryTests(unittest.TestCase):
    def test_shared_scan_namespace_abstract_alias_and_failure(self):
        with TemporaryDirectory() as tmp, patch.object(sys, "path", [tmp, *sys.path]):
            roots = ("fixture_api", "fixture_content")
            for root in roots:
                folder = Path(tmp, root, "nested")
                folder.mkdir(parents=True)
                (folder / "integration").mkdir()
                (folder / "integration" / "ignore.py").write_text("raise AssertionError")
                (folder / "example.py").write_text("""
from engine.plugin.scripts.plugin_script import PluginScript
from engine.plugin.module.plugin_module import PluginModule
class Abstract(PluginScript):
    pass
class Module(PluginModule):
    def bind(self, server):
        server.append(__name__)
class Script(Abstract):
    def startup(self, context, server):
        bus = context.event_bus
        if len(server) != 2:
            raise ValueError("missing bindings")
        bus.subscribe_unbound("probe", lambda: server.append(__name__))
Alias = Script
""")
                for suffix in ("", ".nested", ".nested.example"):
                    self.addCleanup(sys.modules.pop, root + suffix, None)
            scan = PluginClasspathScan(roots)
            injector = Injector()
            from server.app.modules.game_module import GameModule
            GameModule.bind(injector)
            bus = injector.get(EventBus)
            with self.assertRaisesRegex(ValueError, "missing bindings"):
                PluginScriptLoader.start(scan, injector, [])
            server = []
            for module in PluginModuleLoader.load(scan):
                module.bind(server)
            self.assertEqual(PluginScriptLoader.start(scan, injector, server), 2)
            bus.publish_unbound("probe")
            self.assertEqual(server, [r + ".nested.example" for r in roots] * 2)


class CombatBootTests(unittest.TestCase):
    def setUp(self):
        self.order = []
        self.ground = Mock()
        self.server = NS(bus=EventBus(), tick=100, ground_objs=self.ground, npc_world=Mock(),
                         obj_types={526: ObjTypeData(526), 995: ObjTypeData(995)})
        scan = PluginClasspathScan(("api.death_plugin", "content.drops", "content.skills.magic"))
        self.injector = GameServerModule.create_injector(self.server, scan)
        self.server.drop_table_registry = self.injector.get(DropTableRegistry)
        self.server.npc_world.despawn.side_effect = lambda *_: self.order.append("despawn")
        self.server.bus.subscribe_unbound("npc_death", lambda **kw: self.order.append("death"))
        self.ground.spawn_and_send.side_effect = lambda *_: self.order.append("loot")
        self.values = {300: 800}
        varps = NS(get_varp=self.values.get, set_varp=self.values.__setitem__,
                   get_varbit=self.values.get, set_varbit=self.values.__setitem__)
        self.hero = NS(username="hero", varps=varps, cur_x=10, cur_z=10, cur_level=0,
                       combat=NS(action_delay=0), hp=20, stats=[[1, 100]] * 24)
        self.npc = NS(type_id=42, name="target", cur_x=11, cur_z=12, level=0, size=1)
        self.defs = NS(respawn_ticks=5, drops_always=None, drops_weighted=None, drop_obj=526)
        self.magic = magic.MagicPlugin(ProtectedAccessLauncher())
        self.magic.server = self.server
        self.magic.runes = Mock()
        self.magic.runes.attempt_cast.return_value.is_failure = False
        for name in ("cancel", "mes", "_add_xp", "_play_player_anim",
                     "_send_player_spotanim", "_synth_sound"):
            self.enterContext(patch.object(magic, name))
        self.enterContext(patch.object(death_charge, "mes"))
        self.end_gfx = self.enterContext(patch.object(death_charge, "_send_player_spotanim"))

    def kill(self):
        self.server.npc_death_hooks = self.injector.get(NpcDeathHooks)
        state = NS(deaths=[[self.npc, 1]])
        process_deaths(self.server, {42: self.defs}, self.hero, state)
        self.assertEqual(state.deaths, [])

    def cast(self, upgraded=False):
        self.values[16269] = int(upgraded)
        self.magic._cast_death_charge(self.hero, NS(cast_xp=90), 1)
        self.assertEqual(self.hero.death_charge_until, 200)
        self.assertEqual(self.values[12411], 1)

    def test_loot_before_despawn_and_event_no_fallback_on_miss(self):
        self.kill()
        self.ground.spawn_and_send.assert_called_once_with(self.hero, 526, 1, 11, 12, 0)
        self.assertEqual(self.order, ["loot", "despawn", "death"])
        self.server.drop_table_registry.tables[42] = {"always": []}
        self.kill()
        self.assertEqual(self.ground.spawn_and_send.call_count, 1)
        self.assertIsNone(DropTableRegistry().roll(42))

    def test_extra_loot_pet_and_consumption(self):
        pet = next(iter(BY_ITEM_ID))

        class Extra:
            def drops(self, player, npc):
                return [(pet, 1), (995, 7)]

        class Bones(NpcDeathDropHook):
            def try_consume(self, context):
                return context.drop_type.id == 526

        self.injector.add_set_binding(NpcKillExtraDrops, Extra)
        self.injector.add_set_binding(NpcDeathDropHook, Bones)
        with patch("content.pets.pet_rewards.award_pet_item",
                   side_effect=lambda *args: "inventory" if args[-1] == pet else None) as award:
            self.kill()
            self.assertEqual([c.args[-1] for c in award.call_args_list], [526, pet, 995])
            self.assertIs(award.call_args_list[1].args[0], self.hero)
        self.ground.spawn_and_send.assert_called_once_with(self.hero, 995, 7, 11, 12, 0)

    def test_suppression_and_priority(self):
        order = self.order

        class Suppress(NpcDeathDropHook):
            def suppresses_drop_table(self, context):
                return True

        class Extra:
            drops = Mock()

        class Low:
            priority = 1

            def on_kill(self, context):
                order.append(self.priority)

        class High(Low):
            priority = 9

        self.injector.add_set_binding(NpcDeathDropHook, Suppress)
        self.injector.add_set_binding(NpcKillExtraDrops, Extra)
        self.injector.add_set_binding(NpcDeathKillHook, Low)
        self.injector.add_set_binding(NpcDeathKillHook, High)
        self.kill()
        self.assertEqual(self.order, [9, 1, "despawn", "death"])
        Extra.drops.assert_not_called()

    def test_drop_hook_can_depend_on_its_own_worlds_loot_delivery(self):
        calls = []

        class Consume(NpcDeathDropHook):
            def __init__(self, loot: loot_delivery.LootDelivery):
                self.loot = loot

            def try_consume(self, context):
                calls.append((self.loot, context.drop_type))
                return True

        self.injector.add_set_binding(NpcDeathDropHook, Consume)
        self.kill()
        self.assertEqual(calls, [(self.injector.get(loot_delivery.LootDelivery), self.server.obj_types[526])])
        self.ground.spawn_and_send.assert_not_called()

    def test_first_receiver_can_depend_on_loot_and_stops_consumption_and_ground(self):
        calls = []

        class Receive:
            def __init__(self, loot: loot_delivery.LootDelivery):
                calls.append(loot)

            def try_receive(self, receiver, obj, count):
                calls.append((receiver, obj, count))
                return True

        class Later:
            try_receive = Mock()

        class Consume(NpcDeathDropHook):
            try_consume = Mock()

        class Extra:
            def drops(self, player, npc):
                return [(995, 8), (996, 0), (997, -1)]

        self.injector.add_set_binding(NpcDropReceiveHook, Receive)
        self.injector.add_set_binding(NpcDropReceiveHook, Later)
        self.injector.add_set_binding(NpcDeathDropHook, Consume)
        self.injector.add_set_binding(NpcKillExtraDrops, Extra)
        self.injector.validate()
        loot = self.injector.get(loot_delivery.LootDelivery)
        self.assertEqual(calls, [])
        self.kill()
        self.assertEqual(calls, [loot, (self.hero, 526, 1), (self.hero, 995, 8)])
        Later.try_receive.assert_not_called()
        Consume.try_consume.assert_not_called()
        self.ground.spawn_and_send.assert_not_called()

    def test_unclaimed_stack_bypasses_single_item_consumers_and_keeps_plane(self):
        calls = []

        class Receive:
            def try_receive(self, receiver, obj, count):
                calls.append(("receive", obj, count))
                return False

        class Consume(NpcDeathDropHook):
            def try_consume(self, context):
                calls.append(("consume", context.drop_type.id, context.drop_coords.level))
                return True

        class Extra:
            def drops(self, player, npc):
                return [(995, 7)]

        self.npc.level = self.hero.cur_level = 2
        self.injector.add_set_binding(NpcDropReceiveHook, Receive)
        self.injector.add_set_binding(NpcDeathDropHook, Consume)
        self.injector.add_set_binding(NpcKillExtraDrops, Extra)
        self.kill()
        self.assertEqual(calls, [("receive", 526, 1), ("consume", 526, 2), ("receive", 995, 7)])
        self.ground.spawn_and_send.assert_called_once_with(self.hero, 995, 7, 11, 12, 2)

    def test_unresolved_item_type_skips_consume_without_losing_the_drop(self):
        class Consume(NpcDeathDropHook):
            try_consume = Mock()

        self.server.obj_types.clear()
        self.injector.add_set_binding(NpcDeathDropHook, Consume)
        self.kill()
        Consume.try_consume.assert_not_called()
        self.ground.spawn_and_send.assert_called_once_with(self.hero, 526, 1, 11, 12, 0)

    def test_charge_restores_real_bar_once_and_preserves_cooldown(self):
        self.cast()
        self.npc.drops_loot = False
        self.kill()
        self.kill()
        self.assertEqual((self.values[300], self.values[12411], self.values[12138]), (950, 0, 1))
        self.end_gfx.assert_called_once_with(self.hero, 1855)
        self.server.tick = 200
        self.magic._tick_arceuus_timers(self.hero)
        self.assertEqual(self.values[12138], 0)
        self.assertEqual(magic.mes.call_count, 1)
        self.ground.spawn_and_send.assert_not_called()

    def test_upgraded_charge_range_pvp_and_cap(self):
        self.cast(upgraded=True)
        self.hero.last_combat_pvp = 90
        self.kill()
        self.server.tick = 101
        self.npc.level = 1
        self.kill()
        self.npc.level = 0
        self.npc.cur_x = 27
        self.kill()
        self.assertEqual(self.values[300], 800)
        self.npc.cur_x = 26
        self.kill()
        self.assertEqual((self.values[300], self.values[12411]), (950, 1))
        self.kill()
        self.assertEqual((self.values[300], self.values[12411]), (1000, 0))
        self.end_gfx.assert_called_with(self.hero, 3289)

    def test_expired_charge_cannot_restore_before_timer_tick(self):
        self.cast()
        self.server.tick = 200
        self.kill()
        self.magic._tick_arceuus_timers(self.hero)
        self.assertEqual((self.values[300], self.values[12411], self.values[12138]), (800, 0, 0))
        magic._synth_sound.assert_called_with(self.hero, 5056)

    def test_energy_transfer_reads_and_updates_both_real_bars(self):
        target = NS(username="target", varps=Mock())
        target.varps.get_varp.return_value = 500
        with patch.object(self.magic, "_check_lunar_def", return_value=True), patch("api.stats.stats._send_stat"):
            self.magic._cast_energy_transfer(self.hero, target, NS(cast_xp=10))
            self.magic.runes.attempt_cast.assert_not_called()
            self.values[300] = 1000
            self.magic._cast_energy_transfer(self.hero, target, NS(cast_xp=10))
        self.assertEqual(self.values[300], 0)
        target.varps.set_varp.assert_called_once_with(300, 1000)


class WorldBindingTests(unittest.TestCase):
    def test_discovered_extra_drops_stay_in_originating_world(self):
        with TemporaryDirectory() as tmp, patch.object(sys, "path", [tmp, *sys.path]):
            root = Path(tmp, "fixture_drops")
            root.mkdir()
            (root / "module.py").write_text("""
from api.drop_table_plugin.npc_kill_extra_drops import NpcKillExtraDrops
from api.npc.drop_roll import DropTableRegistry
from engine.plugin.module.plugin_module import PluginModule

class Extra:
    def __init__(self, registry: DropTableRegistry):
        self.registry = registry

    def drops(self, player, npc):
        return [(995, len(self.registry.tables))]

from api.death.npc_drop_receive_hook import NpcDropReceiveHook
from content.drops.loot_delivery import LootDelivery

class Receive:
    def __init__(self, loot: LootDelivery):
        self.loot = loot
        self.calls = []

    def try_receive(self, receiver, obj, count):
        self.calls.append((obj, count))
        return False

class Example(PluginModule):
    def bind(self, bindings):
        bindings.add_set_binding(NpcKillExtraDrops, Extra)
        bindings.add_set_binding(NpcDropReceiveHook, Receive)
""")
            for name in ("fixture_drops", "fixture_drops.module"):
                self.addCleanup(sys.modules.pop, name, None)
            scan = PluginClasspathScan(("fixture_drops", "api.death_plugin", "content.drops"))
            worlds = []
            for count in (1, 2):
                world = NS(ground_objs=Mock(), npc_world=Mock(), bus=EventBus(), obj_types={995: ObjTypeData(995)})
                injector = GameServerModule.create_injector(world, scan)
                world.npc_death_hooks = injector.get(NpcDeathHooks)
                registry = injector.get(DropTableRegistry)
                for npc_id in range(count):
                    registry.tables[npc_id] = {"always": []}
                world.loot = injector.get(loot_delivery.LootDelivery)
                worlds.append(world)

            hero = NS(username="probe")
            npc = NS(type_id=0, name="target", cur_x=5, cur_z=8, level=0)
            for count, world in enumerate(worlds, 1):
                process_deaths(world, {0: NS(respawn_ticks=2)}, hero, NS(deaths=[[npc, 1]]))
                world.ground_objs.spawn_and_send.assert_called_once_with(hero, 995, count, 5, 8, 0)
                receive, = world.loot.receive_hooks.get()
                self.assertIs(receive.loot, world.loot)
                self.assertEqual(receive.calls, [(995, count)])
            self.assertEqual(worlds[0].ground_objs.spawn_and_send.call_count, 1)

    def test_duplicate_and_invalid_bindings_fail(self):
        graph = Injector()
        graph.bind(DropTableRegistry, DropTableRegistry)
        with self.assertRaisesRegex(ValueError, "Duplicate binding"):
            graph.bind_instance(DropTableRegistry, DropTableRegistry())
        graph.bind(NpcDeathHooks, NpcDeathHooks)
        with self.assertRaisesRegex(LookupError, "Missing binding"):
            graph.get(NpcDeathHooks)

    def test_route_goal_is_scoped_and_rejects_duplicates(self):
        from engine.interact.loc_route_goals import LocRoute, register_loc_route_goal
        first, second = EventBus(), EventBus()
        register_loc_route_goal(first, 42, lambda *_: (1, 2))
        register_loc_route_goal(second, 42, lambda *_: (3, 4))
        with self.assertRaises(ValueError):
            register_loc_route_goal(first, 42, lambda *_: None)
        for bus, expected in ((first, (1, 2)), (second, (3, 4))):
            route = LocRoute(0, 0, 0, None)
            bus.publish("loc_route_goal", 42, session=None, target={"x": 1, "z": 1}, route=route)
            self.assertEqual(route.destination, expected)

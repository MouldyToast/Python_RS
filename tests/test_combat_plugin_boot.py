"""Exercise module discovery through the same death and energy paths as GameServer."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

from api.combat.death.npc_death import process_deaths
from api.combat.death.npc_death_hooks import NpcDeathHooks, NpcDeathDropHook
from api.npc.drop_roll import DropTableRegistry
from content.drops import loot_delivery
from content.skills.magic import magic, death_charge
from engine.events.event_bus import EventBus, PluginScan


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
from engine.events.event_bus import PluginScript, PluginModule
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
        self.ground.spawn_and_send.side_effect = lambda *_: self.order.append("loot")
        self.values = {300: 800}
        varps = NS(get_varp=self.values.get, set_varp=self.values.__setitem__,
                   get_varbit=self.values.get, set_varbit=self.values.__setitem__)
        self.hero = NS(username="hero", varps=varps, cur_x=10, cur_z=10, cur_level=0,
                       combat=NS(action_delay=0), hp=20, stats=[[1, 100]] * 24)
        self.npc = NS(type_id=42, name="target", cur_x=11, cur_z=12, level=0, size=1)
        self.defs = NS(respawn_ticks=5, drops_always=None, drops_weighted=None, drop_obj=526)
        self.magic = magic.MagicPlugin()
        self.magic.server = self.server
        self.magic.runes = Mock()
        self.magic.runes.attempt_cast.return_value.is_failure = False
        for name in ("cancel", "mes", "_add_xp", "_play_player_anim",
                     "_send_player_spotanim", "_synth_sound"):
            self.enterContext(patch.object(magic, name))
        self.enterContext(patch.object(death_charge, "mes"))
        self.end_gfx = self.enterContext(patch.object(death_charge, "_send_player_spotanim"))

    def kill(self):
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
        self.ground.spawn_and_send.assert_called_once_with(self.hero, 526, 1, 11, 12)
        self.assertEqual(self.order, ["loot", "despawn", "death"])
        self.server.drop_table_registry.tables[42] = {"always": []}
        self.kill()
        self.assertEqual(self.ground.spawn_and_send.call_count, 1)
        self.assertIsNone(DropTableRegistry().roll(42))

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
        self.ground.spawn_and_send.assert_called_once_with(self.hero, 995, 7, 11, 12)

    def test_suppression_and_priority(self):
        hooks = self.server.npc_death_hooks
        hooks.drop_hooks.append(NS(suppresses_drop_table=lambda _: True))
        hooks.extra_drops.append(Mock())
        for priority in (1, 9):
            hooks.add_kill_hook(NS(priority=priority, on_kill=lambda _, p=priority: self.order.append(p)))
        self.kill()
        self.assertEqual(self.order, [9, 1, "despawn", "death"])
        hooks.extra_drops[0].drops.assert_not_called()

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

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.bosses.runtime.boss_combat import _resolve_ref
from api.parsers import sym_resolve
from api.parsers.dumps_loader import DumpsLoader
from api.script.script_dsl import on_if_button, on_if_open, on_op_held, on_op_loc, on_op_npc
from engine.events.event_bus import EventBus
from tests.fixtures import loaded_dumps


class ScriptSymbolsTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(sym_resolve, "_loader", None))

    def test_numeric_registration_before_loading_and_named_duplicates(self):
        bus = EventBus()
        handler = Mock()
        on_op_held(bus, 1, 30806, handler)
        with self.assertRaisesRegex(RuntimeError, "init_resolver"):
            on_op_npc(bus, 1, "hans", handler)
        sym_resolve.init_resolver(loaded_dumps())
        with self.assertRaisesRegex(ValueError, "already registered"):
            on_op_held(bus, 1, "death_charge_scroll", Mock())
        bus.publish("held_op1", 30806)
        handler.assert_called_once_with()

    def test_named_handlers_use_exact_event_keys(self):
        sym_resolve.init_resolver(loaded_dumps())
        bus = EventBus()
        handler = Mock()
        on_op_npc(bus, 1, "hans", handler)
        on_op_loc(bus, 2, "dairy_churn", handler)
        on_if_open(bus, "combat_interface", handler)
        component = "combat_interface:retaliate"
        on_if_button(bus, component, handler)
        self.assertEqual(sym_resolve.resolve_sym("component_tuple", component), (593, 32))
        for event, key in (("npc_op1", 3105), ("loc_op2", 11695),
                           ("if_open", 593), ("if_button", 593 << 16 | 32)):
            with self.subTest(event=event):
                self.assertTrue(bus.publish(event, key))
        self.assertEqual(handler.call_count, 4)
        for kind in ("npc", "obj", "loc", "interface", "component", "component_tuple"):
            with self.subTest(kind=kind), self.assertRaisesRegex(KeyError, "missing_symbol"):
                sym_resolve.resolve_sym(kind, "missing_symbol")
        with self.assertRaisesRegex(ValueError, "unknown kind"):
            sym_resolve.resolve_sym("invalid", "hans")

    def test_command_search_and_script_lookup_follow_each_dump_root(self):
        for number in (0, 42):
            with self.subTest(number=number):
                root = Path(self.enterContext(TemporaryDirectory()))
                (root / "symbols").mkdir()
                (root / "config").mkdir()
                (root / "symbols/npc.sym").write_text(f"{number}\tguide\n")
                (root / "config/dump.npc").write_text(f"// {number}\n[guide]\nname=Tour Guide\n")
                server = SimpleNamespace(dumps_loader=DumpsLoader(root))
                sym_resolve.init_resolver(server.dumps_loader)
                self.assertEqual(sym_resolve.resolve_sym("npc", "guide"), number)
                with self.assertRaisesRegex(KeyError, "Tour_Guide"):
                    sym_resolve.resolve_sym("npc", "Tour_Guide")
                for token in ("guide", "Tour_Guide", "tour"):
                    self.assertEqual(sym_resolve._resolve_id(
                        server, "npc.sym", token, "npc", "dump.npc"), number)

    def test_spot_config_override_is_separate_from_raw_symbol_file(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        (root / "symbols").mkdir()
        (root / "config").mkdir()
        (root / "symbols/spotanim.sym").write_text("3\tspark\n")
        (root / "config/dump.spot").write_text("// 8\n[spark]\n")
        server = SimpleNamespace(dumps_loader=DumpsLoader(root))
        self.assertEqual(_resolve_ref(server, "spotanim", "spotanim.spark"), 8)
        self.assertEqual(sym_resolve.load_sym_names(root, "spotanim.sym")["spark"], 3)

"""Exercise real plugin discovery without a pre-populated module list."""

import ast
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from api.account.character.persistence_registry import PersistenceRegistry
from api.combat.combat_commons import CombatState
from api.combat.combat_weapon.special_attack_registry import (
    CombatPlugin, SpecialAttackRegistry, standalone_registry,
)
from engine.events.event_bus import EventBus
from server.shared.loader.plugin_script_loader import load_plugins


def start(package, bus, server, **kwargs):
    from engine.module.injector import Injector
    injector = Injector()
    injector.bind_instance(SpecialAttackRegistry, server.special_attack_registry)
    return load_plugins(package, bus, server, injector=injector, **kwargs)


def boot():
    server = SimpleNamespace(special_attack_registry=SpecialAttackRegistry(),
                             persistence_registry=PersistenceRegistry(), tick=10)
    bus = EventBus()
    start("content.combat", bus, server)
    start("content.items", bus, server, plugin_type=CombatPlugin)
    server.special_attack_registry.validate()
    return server, bus


class CombatDiscoveryTests(unittest.TestCase):
    def test_boot_finds_specials_item_effects_and_persistence(self):
        server, bus = boot()
        registry = server.special_attack_registry
        self.assertEqual(registry.by_item, standalone_registry().by_item)
        self.assertEqual(len(registry.methods), 11)
        self.assertEqual(len(registry.legacy_handlers), 9)
        self.assertTrue(registry.has_special(34725))
        self.assertIsNotNone(registry.effects(34719).offhand_special)
        self.assertIsNotNone(registry.hooks(3204).target_graphic)
        self.assertIsNotNone(registry.effects(28922).normalize)
        self.assertIsNotNone(registry.hooks(28922).projected_defence)
        player = SimpleNamespace(combat=CombatState())
        player.combat.soulreaper_stacks = 2
        self.assertEqual(server.persistence_registry.save_all(player), {"soulreaper-axe:soul-stacks": 2})
        self.assertEqual(bus.stats(), (2, 0))

    def test_registered_staff_bonus_keeps_zone_scaling_and_cap(self):
        from api.combat.combat_formulas.combat_attributes import CombatStaffAttributes
        from api.combat.combat_formulas.pvn_formulas import MagicMaxHitOperations

        modifier = MagicMaxHitOperations.modify_staff_base_damage
        shadow = {CombatStaffAttributes.TumekensShadow}
        self.assertEqual(modifier(100, 200, 0, set(), set()), 120)
        self.assertEqual(modifier(100, 200, 0, shadow, set()), 160)
        self.assertEqual(modifier(100, 200, 0, shadow, set(), in_toa=True), 180)
        self.assertEqual(modifier(100, 300, 0, shadow, set(), in_toa=True), 200)

    def test_new_module_registers_and_dispatches_without_editing_an_index(self):
        server, bus = boot()
        other, _ = boot()
        registry = server.special_attack_registry
        item = 999999
        self.assertFalse(registry.has_special(item))
        with TemporaryDirectory() as folder, patch.object(sys, "path", [folder, *sys.path]):
            package = Path(folder) / "fixture_specials"
            package.mkdir()
            (package / "__init__.py").touch()
            (package / "example.py").write_text("""
from api.combat.combat_weapon.special_attack_registry import SpecialAttackPlugin
from api.combat.combat_weapon.special_attack_types import CombatSpecial, SpecType

def attack(server, equipment, npc_combat, session, state, npc, spec, weapon, tick, energy):
    session.varps.set_varp(300, energy)
    return True

class Example(SpecialAttackPlugin):
    special = CombatSpecial("example", (999999,), SpecType("Example"), 125,
                            lambda *args: True, attack)
""", encoding="utf-8")
            self.addCleanup(sys.modules.pop, "fixture_specials.example", None)
            self.addCleanup(sys.modules.pop, "fixture_specials", None)
            self.assertEqual(start(package.name, bus, server), 1)
            self.assertTrue(registry.has_special(item))
            self.assertFalse(other.special_attack_registry.has_special(item))
            self.assertFalse(standalone_registry().has_special(item))
            values = {300: 1000, 301: 1}
            session = SimpleNamespace(worn=[None] * 14, varps=SimpleNamespace(
                get_varp=values.get, set_varp=values.__setitem__))
            session.worn[3] = (item, 1)
            self.assertTrue(registry.dispatch(server, None, None, session, CombatState(), None, "melee", 1))
            self.assertEqual(values, {300: 875, 301: 0})
            with self.assertRaisesRegex(ValueError, "Duplicate special"):
                start(package.name, bus, server)

    def test_combat_api_has_no_content_imports(self):
        root = Path(__file__).resolve().parents[1] / "api" / "combat"
        for path in root.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    modules = [node.module or ""]
                elif isinstance(node, ast.Import):
                    modules = [alias.name for alias in node.names]
                else:
                    continue
                for module in modules:
                    self.assertFalse(module == "content" or module.startswith("content."), (path, module))

"""Check that server startup finds specs and instance plugins in boss packages."""

from engine.world import current_world
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.account.character.persistence_registry import PersistenceRegistry
from api.bosses.runtime.encounter_registry import EncounterRegistry
from api.npc.npc_content_loader import load_npc_content
from engine.events.event_bus import EventBus
from engine.events.plugin_scan import PluginScan


class BossContentDiscoveryTest(unittest.TestCase):
    def test_boss_specs_and_instance_scripts_load_from_packages(self):
        expected_specs = {
            "chaos_elemental": (2054,),
            "jad": (3127,),
            "kbd": (239,),
            "vorkath": (8060, 8061),
            "zebak": (11730, 11732),
            "zulrah": (2042, 2043, 2044),
        }
        names = {npc_id: name for name, ids in expected_specs.items() for npc_id in ids}
        entity_defs = SimpleNamespace(npcs={
            npc_id: SimpleNamespace(params={}) for npc_id in names
        })
        registry = EncounterRegistry()
        dumps = Path(__file__).resolve().parents[1] / "data" / "osrs-dumps"
        server = SimpleNamespace(
            dumps_loader=SimpleNamespace(path=dumps),
            persistence_registry=PersistenceRegistry(),
            npc_world=Mock(npcs_in_range=lambda *_: ()),
        )
        bus = EventBus()
        with (
            patch.object(current_world(), "encounters", registry),
            patch("api.instances.instance_script.get_instance_manager", return_value=Mock()),
        ):
            result = load_npc_content(entity_defs, package="content.bosses", server=server)
            self.assertEqual(PluginScan("content.bosses").start(bus, server), 5)

        self.assertEqual(result["spec_ids"], sorted(names))
        for npc_id, name in names.items():
            self.assertEqual(registry.lookup(npc_id).source, f"content.bosses.{name}.spec")

        self.assertFalse(bus.contains("loc_op2", 1816))
        for event, key in (("loc_op1", 1816), ("loc_op5", 1816),
                           ("loc_op1", 1817), ("npc_op1", 8059), ("loc_op2", 46242),
                           ("npc_u_specific", bus.compose_key(11700, 27295)),
                           ("loc_u_obj", 27295), ("obj_op3", 27295)):
            self.assertTrue(bus.contains(event, key), (event, key))

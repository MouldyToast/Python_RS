"""Check that server startup finds specs and instance plugins in boss packages."""

from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock
from content.raids.toa.party.toa_party_manager import ToaPartyManager
from api.instances.boss_instance_registry import BossInstanceRegistry
from api.instances.instance_manager import InstanceManager
from api.combat.combat_weapon.combat_equipment import EquipmentDefs
from api.npc.combat_npc_defs import SeqDurations
from engine.game.ground_obj import GroundObjRegistry

from api.account.character.persistence_registry import PersistenceRegistry
from api.bosses.runtime.encounter_registry import EncounterRegistry
from api.npc.drop_roll import DropTableRegistry
from api.npc.npc_content_loader import load_npc_content
from engine.events.event_bus import EventBus
from engine.game.map_clock import MapClock
from engine.module.injector import Injector
from content.drops.npc_drop_table_kill_hook import NpcDropTableKillHook
from server.shared.loader.plugin_script_loader import load_plugins


class BossContentDiscoveryTest(unittest.TestCase):
    def test_boss_specs_and_instance_scripts_load_from_packages(self):
        expected_specs = {
            "chaos_elemental": (2054,),
            "jad": (3127,),
            "kbd": (239,),
            "vorkath": (8061,),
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
            encounter_registry=registry,
            dumps_loader=SimpleNamespace(path=dumps),
            persistence_registry=PersistenceRegistry(),
        )
        bus = EventBus()
        injector = Injector()
        injector.bind(MapClock, MapClock)
        injector.bind_instance(ToaPartyManager, Mock())
        injector.bind(BossInstanceRegistry, BossInstanceRegistry)
        injector.bind_instance(NpcDropTableKillHook, object())
        injector.bind_instance(InstanceManager, Mock(players={}))
        injector.bind_instance(PersistenceRegistry, server.persistence_registry)
        injector.bind_instance(EncounterRegistry, registry)
        for key in (GroundObjRegistry, EquipmentDefs, SeqDurations):
            injector.bind_instance(key, Mock())
        result = load_npc_content(entity_defs, package="content.bosses", server=server,
                                  drop_registry=DropTableRegistry())
        self.assertEqual(load_plugins("content.bosses", bus, server, injector=injector), 5)

        specs = injector.get(BossInstanceRegistry)
        self.assertEqual(set(specs.keys()), {"kbd", "toa", "vorkath", "zulrah", "jad"})
        self.assertEqual(result["spec_ids"], sorted(names))
        for npc_id, name in names.items():
            self.assertEqual(registry.lookup(npc_id).source, f"content.bosses.{name}.spec")

        for event, key in (("loc_op1", 1816), ("npc_op1", 8059), ("loc_op2", 46242)):
            self.assertTrue(bus.keyed.contains(event, key), (event, key))

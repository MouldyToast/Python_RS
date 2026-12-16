"""Verify the relocated magic plugins against the revision-243 dump."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat.attack_registry import SpellAttackRegistry, SpellAttackRepository
from api.config.refs import components
from api.parsers.dumps_loader import DumpsLoader
from api.parsers.entity_defs import EntityDefs
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.script import script_dsl
from api.skills import production_task
from api.spells.magic_spell_registry import MagicSpellRegistry
from content.skills.magic.ancient_spells import ANCIENT_SPELLS, BIND_SPELLS
from content.skills.magic.crumble_undead import CrumbleUndeadAttack
from engine.events.event_bus import EventBus
from engine.module.injector import Injector
from server.shared.loader.plugin_script_loader import load_plugins


class MagicContentDiscoveryTest(unittest.TestCase):
    def test_magic_plugins_register_spells_and_alchemy(self):
        path = Path(__file__).resolve().parents[1] / "data/osrs-dumps"
        dumps = DumpsLoader(path).load()
        defs = EntityDefs(path).load()
        spells = MagicSpellRegistry().init(dumps, defs)
        attacks = SpellAttackRegistry()
        server = SimpleNamespace(
            dumps_loader=dumps, entity_defs=defs, magic_spell_registry=spells,
            magic_rune_manager=Mock(), spell_attack_manager=object(), tick=100,
            spell_attack_repo=SpellAttackRepository(attacks),
        )
        self.enterContext(patch.object(script_dsl, "_resolver", None))
        self.enterContext(patch.object(production_task, "_TASK_ATTRS", []))
        script_dsl.init_resolver(dumps, defs)

        bus = EventBus()
        injector = Injector()
        injector.bind(ProtectedAccessLauncher, ProtectedAccessLauncher)
        with self.assertNoLogs("rsprox.events", level="ERROR"):
            self.assertEqual(load_plugins("content.skills.magic", bus, server, injector=injector), 6)

        self.assertEqual(len(attacks.spell_ids()), 40)
        for data in (*ANCIENT_SPELLS.values(), *BIND_SPELLS.values()):
            self.assertTrue(attacks.contains(data["obj"]))
        crumble = defs.objs_by_sym["39_crumble_undead"].id
        self.assertIsInstance(attacks.get(crumble), CrumbleUndeadAttack)

        inv_component = (components.inventory_items[0] << 16) | components.inventory_items[1]
        for sym in ("21_low_alchemy", "55_high_alchemy"):
            spell = spells.get_obj_spell(defs.objs_by_sym[sym].id)
            key = EventBus.compose_long_key(spell.component, inv_component)
            self.assertTrue(bus.keyed.contains("if_button_t", key))

        from content.skills.magic import magic
        examine = spells.get_obj_spell(defs.objs_by_sym["66_monster_examine"].id)
        server.magic_rune_manager.attempt_cast.return_value.is_failure = False
        player = SimpleNamespace(abort_route=Mock(), combat=SimpleNamespace(action_delay=0, target_index=None),
                                 stats=[(99, 99)] * 24)
        npc = SimpleNamespace(slot_id=30, name="Test", hp=12, max_hp=12)
        with (patch.object(magic, "_play_player_anim"), patch.object(magic, "_send_player_spotanim"),
              patch.object(magic, "_send_npc_spotanim") as npc_effect,
              patch.object(magic, "_synth_sound"), patch.object(magic, "_add_xp"),
              patch.object(magic, "mes")):
            self.assertTrue(bus.publish("npc_t", examine.component, session=player, npc=npc))
        npc_effect.assert_called_once_with(player, 30, magic.lunar_defs.MONSTER_EXAMINE_NPC_GFX)
        server.magic_rune_manager.attempt_cast.assert_called_once_with(player, examine)

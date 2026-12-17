from collections import deque
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat.attack_registry import SpellAttackRegistry, SpellAttackRepository
from api.combat.combat_commons.types import CombatState
from api.combat.combat_manager.magic_rune_manager import MagicRuneManager, VARBIT_SPELLBOOK
from api.spells_runes.magic_rune_repos import init_rune_repositories
from api.stats.stats import STAT_DEFENCE, STAT_HITPOINTS, STAT_MAGIC, STAT_PRAYER, init_stats, xp_for_level
from api.config.refs import components
from api.parsers.dumps_loader import DumpsLoader
from api.parsers.entity_defs import EntityDefs
from api.script import script_dsl
from api.skills import production_task
from api.spells.magic_spell_registry import MagicSpellRegistry
from content.skills.magic.ancient_spells import ANCIENT_SPELLS, BIND_SPELLS
from content.skills.magic.crumble_undead import CrumbleUndeadAttack
from engine.events.event_bus import EventBus, load_plugins
from engine.game.inv import INV_INVENTORY, _get_inv
from engine.game.player_queue import delay
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.process.player_input_process import PlayerInputProcess
from game_server import PlayerSession
from net import client_encoders, effect_codecs, player_codecs
from net.player_info import PlayerInfoState
from net.protocol import encode_inv_full


class MagicContentDiscoveryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "data/osrs-dumps"
        dumps = DumpsLoader(path).load()
        defs = EntityDefs(path).load()
        spells = MagicSpellRegistry().init(dumps, defs)
        cls.spells, cls.defs, cls.dumps = spells, defs, dumps
        cls.runes = MagicRuneManager(entity_defs=defs, **init_rune_repositories(dumps, defs))

    def setUp(self):
        attacks = self.attacks = SpellAttackRegistry()
        self.server = SimpleNamespace(
            tick=100, dumps_loader=self.dumps, entity_defs=self.defs, magic_spell_registry=self.spells,
            magic_rune_manager=self.runes, spell_attack_manager=object(),
            spell_attack_repo=SpellAttackRepository(attacks),
        )
        self.enterContext(patch.object(script_dsl, "_resolver", None))
        self.enterContext(patch.object(production_task, "_TASK_ATTRS", []))
        script_dsl.init_resolver(self.dumps, self.defs)

        self.bus = EventBus()
        with self.assertNoLogs("rsprox.events", level="ERROR"):
            self.assertEqual(load_plugins("content.skills.magic", self.bus, self.server), 6)

    def test_magic_plugins_register_spells_and_alchemy(self):
        self.assertEqual(len(self.attacks.spell_ids()), 40)
        for data in (*ANCIENT_SPELLS.values(), *BIND_SPELLS.values()):
            self.assertTrue(self.attacks.contains(data["obj"]))
        crumble = self.defs.objs_by_sym["39_crumble_undead"].id
        self.assertIsInstance(self.attacks.get(crumble), CrumbleUndeadAttack)

        inv_component = (components.inventory_items[0] << 16) | components.inventory_items[1]
        for sym in ("21_low_alchemy", "55_high_alchemy"):
            spell = self.spells.get_obj_spell(self.defs.objs_by_sym[sym].id)
            key = EventBus.compose_key(spell.component, inv_component)
            self.assertTrue(self.bus.contains("if_button_t", key))

    def lunar_player(self, hp=8):
        player = PlayerSession("tester", 1, None, None, None, Mock(), fully_ready=True,
                               packet_writer=Mock(), player_info_state=PlayerInfoState(1))
        player.varps = Mock(get_varbit=lambda bit: 2 if bit == VARBIT_SPELLBOOK else 0,
                            flush_changed=lambda: ())
        player.stats = init_stats()
        player.stats[STAT_MAGIC] = [79, xp_for_level(79) * 100]
        player.stats[STAT_HITPOINTS][1] += 99
        player.hp = hp
        player.combat = CombatState()
        player.worn = [None] * 14
        player.incoming_packets = deque()
        inv = _get_inv(player)
        inv[:3] = [(9075, 4), (564, 2), (559, 10)]
        return player

    def cast(self, player, child, target=None):
        players = {player.player_index: player}
        uid = 218 << 16 | child
        if target is None:
            packet, payload = client_encoders.if_buttonx(uid, 1)
        else:
            players[target.player_index] = target
            packet, payload = client_encoders.opplayert(uid, -1, -1, target.player_index)
        player.incoming_packets.append((packet[0], payload))
        dispatcher = InteractionDispatcher(self.defs, Mock(), players=players)
        dispatcher.bus = self.bus
        inputs = PlayerInputProcess(Mock(), dispatcher, self.bus, None, Mock())
        inputs.process(player)
        inputs.logout_process.queue_logout.assert_not_called()

    def tick(self, player):
        self.bus.publish_unbound("player_tick", session=player, tick=self.server.tick)
        self.server.tick += 1

    def arceuus_player(self):
        player = self.lunar_player()
        bits = {VARBIT_SPELLBOOK: 3}
        player.varps = Mock(get_varbit=lambda bit: bits.get(bit, 0),
                            set_varbit=bits.__setitem__, flush_changed=lambda: ())
        player.stats[STAT_PRAYER] = [12, xp_for_level(50) * 100 + 73]
        player.run_energy = 85.25
        _get_inv(player)[:3] = [(566, 2), (556, 6), None]
        return player

    def test_vile_vigour_spends_current_prayer_once_and_clears_after_17_ticks(self):
        player = self.arceuus_player()
        xp = player.stats[STAT_PRAYER][1]
        self.cast(player, 186)
        self.cast(player, 186)
        inv = _get_inv(player)
        self.assertEqual(inv[:2], [(566, 1), (556, 3)])
        self.assertEqual(player.stats[STAT_PRAYER], [0, xp])
        self.assertEqual(player.run_energy, 97.25)
        self.assertEqual(player.player_info_state.pending_seq, (8978, 0))
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], [
            encode_inv_full(INV_INVENTORY, inv)[:2],
            player_codecs.update_stat(STAT_PRAYER, 0, xp // 100),
            player_codecs.run_energy(9725),
            player_codecs.update_stat(STAT_MAGIC, 79, xp_for_level(79) + 76),
            effect_codecs.player_spot(1, 1876, 0, 0, 0),
            effect_codecs.synth_sound(5049),
        ])
        player.stats[STAT_PRAYER][0] = 10
        while self.server.tick < 117:
            self.tick(player)
        self.assertEqual(player.varps.get_varbit(12292), 1)
        self.cast(player, 186)
        self.assertEqual(player.run_energy, 97.25)
        self.tick(player)
        self.assertEqual(player.varps.get_varbit(12292), 0)
        self.cast(player, 186)
        self.assertEqual(player.stats[STAT_PRAYER], [7, xp])
        self.assertEqual(player.run_energy, 100)
        self.assertEqual(inv[:2], [None, None])

    def test_vile_vigour_rejects_invalid_casts_without_spending_resources(self):
        for reason in ("full", "prayer", "runes", "level", "book", "delay", "dying", "dead"):
            with self.subTest(reason=reason):
                player = self.arceuus_player()
                inv = _get_inv(player)
                if reason == "full":
                    player.run_energy = 100
                elif reason == "prayer":
                    player.stats[STAT_PRAYER][0] = 0
                elif reason == "runes":
                    inv[1] = (556, 2)
                elif reason == "level":
                    player.stats[STAT_MAGIC][0] = 65
                elif reason == "book":
                    player.varps.set_varbit(VARBIT_SPELLBOOK, 2)
                elif reason == "delay":
                    delay(player, 1)
                elif reason == "dying":
                    player.combat.dying_ticks = 0
                elif reason == "dead":
                    player.hp = 0
                before = (player.run_energy, player.stats[STAT_PRAYER][:], player.stats[STAT_MAGIC][:], list(inv))
                self.cast(player, 186)
                self.assertEqual((player.run_energy, player.stats[STAT_PRAYER], player.stats[STAT_MAGIC], list(inv)), before)
                self.assertEqual(player.varps.get_varbit(12292), 0)

    def test_login_clears_saved_vile_vigour_bit_without_a_running_timer(self):
        player = self.arceuus_player()
        player.varps.set_varbit(12292, 1)
        self.bus.publish_unbound("session_engine_login", session=player, players={1: player})
        self.assertEqual(player.varps.get_varbit(12292), 0)

    def test_energy_transfer_sends_run_energy_only_to_target_after_paying_costs(self):
        caster = self.lunar_player(20)
        caster.stats[STAT_MAGIC] = [91, xp_for_level(91) * 100]
        caster.stats[STAT_DEFENCE] = [40, xp_for_level(40) * 100]
        caster.run_energy = 35
        target = self.lunar_player()
        target.username, target.player_index, target.run_energy = "other", 2, 27
        caster.varps.get_varp.return_value = 999
        target.varps.get_varp.return_value = 500
        inv = _get_inv(caster)
        inv[:3] = [(9075, 3), (563, 2), (561, 1)]
        self.cast(caster, 144, target)
        self.assertEqual((caster.hp, target.run_energy), (20, 27))
        self.assertEqual(inv[:3], [(9075, 3), (563, 2), (561, 1)])
        target.packet_writer.send_raw.assert_not_called()
        caster.varps.get_varp.return_value = 1000
        self.cast(caster, 144, target)
        self.assertEqual(inv[:3], [None] * 3)
        self.assertEqual((caster.hp, caster.run_energy, target.run_energy), (10, 35, 100))
        self.assertEqual(caster.stats[STAT_HITPOINTS], [10, 115499])
        self.assertEqual(caster.stats[STAT_MAGIC][1], (xp_for_level(91) + 100) * 100)
        caster.varps.set_varp.assert_any_call(300, 0)
        target.varps.set_varp.assert_called_once_with(300, 1000)
        energy = player_codecs.run_energy(10000)
        for player, count in ((caster, 0), (target, 1)):
            packets = [c.args for c in player.packet_writer.send_raw.call_args_list]
            self.assertEqual(packets.count(energy), count)

    def test_dream_consumes_once_and_heals_current_hp_without_changing_xp(self):
        player = self.lunar_player()
        hp_row = player.stats[STAT_HITPOINTS].copy()
        self.cast(player, 130)
        self.cast(player, 130)
        inv = _get_inv(player)
        self.assertEqual(inv[:3], [(9075, 2), (564, 1), (559, 5)])
        self.assertEqual(player.player_info_state.pending_seq, (7627, 0))
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list], [
            encode_inv_full(INV_INVENTORY, inv)[:2],
            player_codecs.update_stat(STAT_MAGIC, 79, xp_for_level(79) + 82),
        ])
        player.packet_writer.reset_mock()
        for _ in range(33):
            self.tick(player)
        self.assertEqual(player.hp, 8)
        self.assertEqual([c.args for c in player.packet_writer.send_raw.call_args_list],
                         [effect_codecs.player_spot(1, 277, 0, 0, 0)] * 8)
        self.tick(player)
        self.assertEqual(player.hp, 9)
        self.assertEqual(player.packet_writer.send_raw.call_args.args,
                         player_codecs.update_stat(STAT_HITPOINTS, 9, hp_row[1] // 100))
        for _ in range(34):
            self.tick(player)
        self.assertEqual(player.hp, 10)
        self.assertEqual(player.stats[STAT_HITPOINTS], hp_row)
        self.assertEqual(player.player_info_state.pending_seq, (7628, 0))
        self.assertIsNone(player.dream_state)
        self.assertEqual(player.combat.action_delay, 169)
        player.packet_writer.reset_mock()
        self.tick(player)
        player.packet_writer.send_raw.assert_not_called()

    def test_dream_refusals_spend_nothing(self):
        for reason in ("full", "boosted", "missing", "level", "book", "delay", "locked", "dying", "dead"):
            with self.subTest(reason=reason):
                player = self.lunar_player({"full": 10, "boosted": 12, "dead": 0}.get(reason, 8))
                inv = _get_inv(player)
                if reason == "missing":
                    inv[2] = (559, 4)
                if reason == "level":
                    player.stats[STAT_MAGIC][0] = 78
                if reason == "locked":
                    delay(player, 1)
                if reason == "book":
                    player.varps.get_varbit = lambda _: 0
                if reason == "dying":
                    player.combat.dying_ticks = 0
                if reason == "delay":
                    player.combat.action_delay = 101
                before = list(inv)
                self.cast(player, 130)
                self.assertIsNone(getattr(player, "dream_state", None))
                self.assertEqual(list(inv), before)
                self.assertEqual(player.stats[STAT_MAGIC][1], xp_for_level(79) * 100)
                if reason in ("full", "boosted"):
                    self.assertIn(b"already full", player.packet_writer.send_raw.call_args.args[1])

    def test_dream_wakes_on_movement_before_first_tick_or_on_heal_tick(self):
        for ticks, field in ((0, "cur_x"), (33, "cur_z"), (33, "cur_level")):
            with self.subTest(ticks=ticks, field=field):
                player = self.lunar_player()
                self.cast(player, 130)
                for _ in range(ticks):
                    self.tick(player)
                setattr(player, field, getattr(player, field) + 1)
                player.packet_writer.reset_mock()
                self.tick(player)
                self.assertEqual(player.hp, 8)
                self.assertEqual(player.player_info_state.pending_seq, (7628, 0))
                self.assertIsNone(player.dream_state)
                self.assertEqual(player.combat.action_delay, self.server.tick + 1)
                player.packet_writer.send_raw.assert_not_called()

    def test_death_on_heal_tick_cancels_dream_without_overwriting_death_sequence(self):
        player = self.lunar_player()
        self.cast(player, 130)
        for _ in range(33):
            self.tick(player)
        player.combat.dying_ticks = 1
        player.hp = 0
        player.player_info_state.set_sequence(836)
        player.packet_writer.reset_mock()
        self.tick(player)
        self.assertIsNone(player.dream_state)
        self.assertEqual(player.hp, 0)
        self.assertEqual(player.player_info_state.pending_seq, (836, 0))
        player.packet_writer.send_raw.assert_not_called()

    def test_lunar_healing_transfers_preserve_both_players_hp_xp(self):
        caster = self.lunar_player(10)
        caster.stats[STAT_MAGIC] = [95, xp_for_level(95) * 100]
        caster.stats[STAT_DEFENCE] = [40, xp_for_level(40) * 100]
        inv = _get_inv(caster)
        inv[:3] = [(9075, 7), (563, 9), (565, 4)]
        target = self.lunar_player(7)
        self.bus.publish("player_t", 218 << 16 | 145, session=caster, target=target)
        self.assertEqual((caster.hp, target.hp), (7, 10))
        self.assertEqual(inv[:3], [(9075, 4), (563, 6), (565, 3)])
        self.server.tick += 5
        target.hp = 6
        other = self.lunar_player(8)
        self.server._players = {1: caster, 2: target, 3: other}
        self.bus.publish("if_button", 218 << 16 | 148, session=caster, op=1)
        self.assertEqual((caster.hp, target.hp, other.hp), (2, 8, 10))
        self.assertEqual(inv[:3], [None] * 3)
        for player in (caster, target, other):
            self.assertEqual(player.stats[STAT_HITPOINTS], [10, 115499])

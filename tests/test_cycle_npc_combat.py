from collections import defaultdict
from tests.movement_fixture import movement_processor
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, call, patch

from api.combat.combat import CombatSystem
from api.mechanics.toxins.npc_poison import NpcToxins
from api.combat.combat_commons.types import (
    ANIM_PRIO_ATTACK, ANIM_PRIO_DEFEND, CombatState, PendingHit,
)
from api.player_output.output import _play_npc_anim, _play_player_anim
from api.stats.stats import STAT_DEFENCE, STAT_HITPOINTS
from content.bosses.vorkath.mechanics import _hit as vorkath_impact
from api.cheat.bot import BotScript
from api.mechanics.toxins.npc_burns import NpcBurns
from engine.events.event_bus import EventBus
from engine.game.npc_world import NpcWorld
from engine.game.proj_types import PROJ_ARROW, proj_end_time, proj_hit_delay
from engine.game.map_clock import MapClock
from api.game_process.game_cycle import GameCycle
from api.game_process.player.player_main_process import PlayerMainProcess
from game_server import PlayerSession


class NpcCombatCycleTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.npc_world = NpcWorld()
        self.npc_world._spawn(42, 3200, 3200, 0, stationary=True)
        self.npc = self.npc_world.get(1)
        self.npc.movement_locked = True
        self.npc.hp = self.npc.max_hp = 10
        self.npc.target_index = 1
        self.npc.drops_loot = False
        self.defs = SimpleNamespace(
            attack_style="melee", attackrate=10, attack_type="crush",
            attack_anim=600, attack_sound=1, attack=1, strength=1,
            ranged=1, attack_melee=1, attack_ranged=1, melee_strength=1,
            ranged_strength=1, attack_range=8, death_anim=601,
            death_sound=2, defend_sound=3, drop_obj=-1, respawn_ticks=20,
        )
        self.bus = EventBus()
        self.combat = CombatSystem.__new__(CombatSystem)
        self.combat.npc_toxins = NpcToxins()
        self.combat.burns = NpcBurns()
        self.combat.step_factory = Mock()
        self.combat.ray_cast_validator = Mock()
        self.combat.server = SimpleNamespace(
            npc_world=self.npc_world, combat_system=self.combat, bus=self.bus,
        )
        self.combat.npc_combat = SimpleNamespace(file_cards={}, get=lambda _: self.defs)
        self.combat.seq_durations = {601: 2}
        self.combat.equipment = Mock(stance_type_style=lambda *_: (0, "accurate"))
        self.player = self.new_player(1)
        self.player.combat.engaged_npcs.add(1)
        self.players = {1: self.player}
        clock = MapClock()
        self.cycle = GameCycle(
            clock,
            self.npc_world, Mock(), Mock(), Mock(),
            PlayerMainProcess(clock, self.bus, self.combat, movement_processor(), Mock()),
            Mock(process=AsyncMock()), self.players, bus=self.bus, combat_system=self.combat,
        )
        self.cycle.map_clock.cycle = 100
        for name, kwargs in (
            ("worn_bonuses", {"return_value": defaultdict(int)}),
            ("_player_block_anim", {"return_value": 602}),
            ("random.random", {"return_value": 0}),
            ("random.randint", {"return_value": 3}),
            ("_broadcast_proj_anim", {}),
        ):
            self.start_patch(f"api.combat.combat_scripts.combat_nvp.{name}", **kwargs)
        self.start_patch("api.combat.combat.CombatSystem.process_tick")

    def start_patch(self, name, **kwargs):
        patcher = patch(name, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    @staticmethod
    def new_player(index):
        player = PlayerSession(
            f"player{index}", index, None, None, None, Mock(),
            player_info_state=Mock(pending_hitsplats=[]), packet_writer=Mock(),
            fully_ready=True,
        )
        player.cur_x, player.cur_z, player.cur_level = 3201, 3200, 0
        player.combat = CombatState()
        player.hp = player.max_hp = 30
        player.stats.update({STAT_HITPOINTS: (30, 0), STAT_DEFENCE: (30, 0)})
        player.worn = [None] * 12
        player.music_mode = 1
        player.multiway_active = False
        player.varps = Mock(
            get_varp=lambda varp: int(varp == 172),
            get_varbit=lambda _: 0,
            flush_changed=lambda: (),
        )
        return player

    async def test_melee_swing_precedes_controllers_and_lands_next_tick(self):
        events = []

        def controller(tick, bus):
            events.append(("controller", tick, self.npc.anim_id))

        def player_timer(session, tick):
            events.append(("player", tick, self.npc.anim_id))

        def interaction(session, map_loader, bus, tick):
            if tick == 100:
                _play_player_anim(session, session.combat, 603, ANIM_PRIO_ATTACK)

        self.bus.subscribe_unbound("player_tick", player_timer)
        with (
            patch("api.game_process.game_cycle.process_controllers", side_effect=controller),
            patch("engine.interact.interaction_processor.process_interaction",
                  side_effect=interaction),
        ):
            await self.cycle.tick()
            self.assertEqual(self.npc.render_sequence[1:], (600, 0))
            self.assertEqual(self.player.hp, 30)
            self.assertEqual([hit.land_tick for hit in self.player.combat.incoming_hits], [101])
            self.assertEqual(self.player.combat.player_retaliate_queue, [[1, 101]])
            self.assertEqual(self.player.player_info_state.set_sequence.call_args_list,
                             [call(602, 0), call(603, 0)])
            await self.cycle.tick()

        self.assertEqual(events[:2], [("controller", 100, 600), ("player", 100, 600)])
        self.assertEqual(self.player.hp, 27)
        self.assertEqual(self.player.combat.player_retaliate_queue, [])

    async def test_projectile_uses_flight_time_for_damage_and_defend_animation(self):
        self.defs.attack_style = "ranged"
        self.player.cur_x = 3207
        end_time = proj_end_time(PROJ_ARROW, 7)
        delay = proj_hit_delay(end_time)
        self.assertGreater(delay, 1)

        for _ in range(delay):
            await self.cycle.tick()
            self.assertEqual(self.player.hp, 30)
        self.player.player_info_state.set_sequence.assert_called_once_with(602, end_time)
        await self.cycle.tick()
        self.assertEqual(self.player.hp, 27)

    async def test_other_players_queued_hit_kills_before_npc_swing(self):
        other = self.new_player(2)
        self.players[2] = other
        other.combat.pending_hits.append(PendingHit(1, 10, 1))
        sequences = []
        self.bus.subscribe_unbound("player_tick", lambda **_: sequences.append(self.npc.anim_id))

        await self.cycle.tick()
        self.assertTrue(self.npc.dead)
        self.assertEqual(other.combat.deaths, [[self.npc, 2]])
        self.assertEqual(self.player.combat.incoming_hits, [])
        self.assertEqual(sequences, [601, 601])
        self.assertEqual(self.npc.anim_priority, 0)

        await self.cycle.tick()
        self.assertIs(self.npc_world.get(1), self.npc)
        await self.cycle.tick()
        self.assertIsNone(self.npc_world.get(1))

    async def test_delayed_controller_impact_lands_on_its_existing_tick(self):
        self.npc.action_delay = 110
        with patch("api.game_process.game_cycle.process_controllers",
                   side_effect=lambda tick, bus: vorkath_impact(self.player, self.npc, 3, tick)):
            await self.cycle.tick()

        self.assertEqual(self.player.hp, 27)

    async def test_other_players_defend_animation_cannot_override_npc_attack(self):
        other_state = CombatState()
        shown = []

        def player_timer(**_):
            _play_npc_anim(other_state, self.npc, 603, ANIM_PRIO_DEFEND)
            shown.append(self.npc.anim_id)

        self.bus.subscribe_unbound("player_tick", player_timer)
        await self.cycle.tick()
        self.assertEqual(shown, [600])
        self.assertEqual(self.npc.anim_priority, 0)
        _play_npc_anim(other_state, self.npc, 603, ANIM_PRIO_ATTACK)
        self.assertEqual(self.npc.anim_id, 603)

    async def test_bot_participates_in_npc_combat_without_entering_player_output(self):
        bot = self.new_player(1900)
        bot.idle = 1
        bot.combat.engaged_npcs.add(1)
        self.npc.target_index = bot.slot_id
        script = BotScript()
        script.server = SimpleNamespace(
            combat_system=self.combat, player_registry=Mock(), main_process=Mock(),
        )
        script.bus = self.bus
        script._last_tick = -1
        self.bus.subscribe_unbound("npc_combat_participants", script._add_combatants)
        self.bus.subscribe_unbound("player_tick", script._on_tick)

        with patch("api.cheat.bot._BOTS", [bot]), patch("api.cheat.bot._flavour"):
            await self.cycle.tick()

        self.assertEqual(bot.player_info_state.method_calls[:3],
                         [call.clear_pending(), call.set_sequence(602, 0), call.prepare_tick()])
        self.assertEqual([hit.land_tick for hit in bot.combat.incoming_hits], [101])
        self.assertEqual(self.players, {1: self.player})

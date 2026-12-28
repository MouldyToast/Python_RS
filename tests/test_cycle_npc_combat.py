from collections import defaultdict
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, call, patch

from api.bosses.runtime.effect_interpreter import EffectInterpreter, NpcRoll
from api.bosses.spec.damage_expr import Accuracy, Fixed
from api.bosses.spec.effect import Hit, Projectile
from api.combat.combat import CombatSystem
from api.combat.combat_manager.special_attack_manager import _finish_melee_hit
from api.combat.combat_formulas.combat_formulas import hit_chance
from api.combat.combat_scripts.combat_nvp import _npc_swing
from api.combat.combat_weapon.combat_equipment import PARAM_DEFENCE_MAGIC, PARAM_DEFENCE_RANGED
from api.combat.combat_scripts.pvn_combat_script import PvNCombatScript
from api.mechanics.toxins.npc_poison import NpcToxins
from api.combat.combat_commons.types import (
    ANIM_PRIO_ATTACK, ANIM_PRIO_DEFEND, CombatState, HitImpact, HitType, IncomingHit, PendingHit,
)
from api.player_output.output import _play_npc_anim, _play_player_anim
from api.stats.stats import STAT_DEFENCE, STAT_HITPOINTS, STAT_MAGIC
from content.bosses.vorkath.mechanics import _hit as vorkath_impact
from api.cheat.bot import BotScript
from api.mechanics.toxins.npc_burns import NpcBurns
from engine.events.event_bus import EventBus
from engine.game.npc_world import NpcWorld
from engine.game.proj_types import PROJ_ARROW, PROJ_MAGIC_SPELL, proj_end_time, proj_hit_delay
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.game_cycle import GameCycle
from engine.process.player_main_process import PlayerMainProcess
from net.player_session import PlayerSession


class NpcCombatCycleTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.npc_world = NpcWorld()
        self.npc_world.spawn(42, 3200, 3200, 0, stationary=True)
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
        self.combat.server = SimpleNamespace(
            bots=[],
            npc_world=self.npc_world, combat_system=self.combat, bus=self.bus,
        )
        self.combat.npc_combat = SimpleNamespace(file_cards={}, get=lambda _: self.defs)
        self.combat.seq_durations = {601: 2}
        self.combat.equipment = Mock(stance_type_style=lambda *_: (0, "accurate"))
        self.player = self.new_player(1)
        self.player.combat.engage(self.npc)
        self.players = {1: self.player}
        self.cycle = GameCycle(
            self.npc_world, Mock(), Mock(), Mock(),
            PlayerMainProcess(self.bus, self.combat, None, Mock()),
            Mock(process=AsyncMock()), self.players, bus=self.bus, combat_system=self.combat,
        )
        self.cycle.tick = 100
        for name, kwargs in (
            ("worn_bonuses", {"return_value": defaultdict(int)}),
            ("defend_anim_data.player_block_anim", {"return_value": 602}),
            ("random.random", {"return_value": 0}),
            ("random.randint", {"return_value": 3}),
        ):
            self.start_patch(f"api.combat.combat_scripts.combat_nvp.{name}", **kwargs)
        self.start_patch("api.bosses.runtime.boss_fx._broadcast_proj_anim")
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
        player.stats = {STAT_HITPOINTS: (30, 0), STAT_DEFENCE: (30, 0)}
        player.worn = [None] * 12
        player.music_mode = 1
        player.multiway_active = False
        player.varps = Mock(
            get_varp=lambda varp: int(varp == 172),
            get_varbit=lambda _: 0,
            flush_changed=lambda: (),
        )
        return player

    def test_forced_engagement_requires_live_actors_and_uses_world_clock(self):
        npc = self.npc_world.spawn(42, 3201, 3201, 0)
        self.npc_world.process_world_main(70)
        self.player.logged_in = False
        self.assertFalse(self.combat.engage_npc(npc, self.player))
        self.player.logged_in = True
        self.player.combat.dying_ticks = 2
        self.assertFalse(self.combat.engage_npc(npc, self.player))
        self.player.combat.dying_ticks = -1
        self.assertIsNone(npc.target_index)
        self.assertNotIn(npc.index, self.player.combat.engaged_npcs)
        self.defs.hitpoints = 50
        self.assertTrue(self.combat.engage_npc(npc, self.player))
        self.assertEqual((npc.hp, npc.action_delay), (50, 75))
        self.assertIn(npc.index, self.player.combat.engaged_npcs)
        self.npc_world.process_world_main(73)
        self.assertTrue(self.combat.engage_npc(npc, self.player))
        self.assertEqual(npc.action_delay, 75)
        self.npc_world.delete(npc)
        self.assertFalse(self.combat.engage_npc(npc, self.player))

    async def test_melee_swing_precedes_controllers_and_lands_next_tick(self):
        events = []

        def controller(manager, tick):
            events.append(("controller", tick, self.npc.anim_id))

        def player_timer(session, tick):
            events.append(("player", tick, self.npc.anim_id))

        def interaction(session, map_loader, bus, tick):
            if tick == 100:
                _play_player_anim(session, session.combat, 603, ANIM_PRIO_ATTACK)

        self.bus.subscribe_unbound("player_tick", player_timer)
        with (
            patch("engine.game_cycle.process_controllers", side_effect=controller),
            patch("engine.interact.interaction_processor.process_interaction",
                  side_effect=interaction),
        ):
            await self.cycle.run_cycle()
            self.assertEqual(self.npc.render_sequence[1:], (600, 0))
            self.assertEqual(self.player.hp, 30)
            self.assertEqual([hit.land_tick for hit in self.player.combat.incoming_hits], [101])
            [(target, ready)] = self.player.combat.player_retaliate_queue
            self.assertIs(target.npc, self.npc)
            self.assertEqual(ready, 101)
            self.assertEqual(self.player.player_info_state.set_sequence.call_args_list,
                             [call(602, 0), call(603, 0)])
            await self.cycle.run_cycle()

        self.assertEqual(events[:2], [("controller", 100, 600), ("player", 100, 600)])
        self.assertEqual(self.player.hp, 27)
        self.assertEqual(self.player.combat.player_retaliate_queue, [])

    async def test_auto_retaliation_cannot_replace_protected_movement_but_damage_lands(self):
        from engine.game.movement import run_movement

        self.player.varps.get_varp = lambda _: 0
        self.combat.equipment.weapon_fx.return_value.speed = 4
        self.npc.defn = SimpleNamespace(ops={2: "Attack"}, name="Attacker", size=1)
        attack, finish = Mock(), Mock()
        self.bus.subscribe("npc_op2", self.npc.type_id, attack)
        await self.cycle.run_cycle()
        run_movement(self.player, 2, lambda _: None, finish)
        await self.cycle.run_cycle()
        self.assertEqual(self.player.hp, 27)
        self.assertEqual(self.player.combat.player_retaliate_queue, [])
        finish.assert_not_called()
        await self.cycle.run_cycle()
        finish.assert_called_once_with(self.player, True)
        attack.assert_not_called()

    async def test_live_retaliation_binds_original_attacker_and_applies_flinch(self):
        self.player.varps.get_varp = lambda _: 0
        self.combat.equipment.weapon_fx.return_value.speed = 4
        self.npc.defn = SimpleNamespace(ops={2: "Attack"}, name="Attacker", size=1)
        attack = Mock()
        self.bus.subscribe("npc_op2", self.npc.type_id, attack)
        await self.cycle.run_cycle()
        await self.cycle.run_cycle()
        self.assertEqual(self.player.action_delay, 103)
        attack.assert_called_once()
        self.assertIs(attack.call_args.kwargs["npc"], self.npc)
        self.assertEqual(self.player.hp, 27)

    async def test_retaliation_cannot_target_a_new_life_but_incoming_hit_lands(self):
        self.player.varps.get_varp = lambda _: 0
        self.combat.equipment.weapon_fx.return_value.speed = 4
        self.npc.defn = SimpleNamespace(ops={2: "Attack"}, name="Attacker", size=1)
        self.bus.subscribe("npc_op2", self.npc.type_id, Mock())
        await self.cycle.run_cycle()
        self.assertTrue(self.player.combat.player_retaliate_queue)
        delay = self.player.action_delay
        self.npc.spawn_generation += 1
        await self.cycle.run_cycle()
        self.assertEqual(self.player.hp, 27)
        self.assertEqual(self.player.action_delay, delay)
        self.assertIsNone(self.player.interaction)
        self.assertFalse(self.player.combat.player_retaliate_queue)

    async def test_projectile_uses_flight_time_for_damage_and_defend_animation(self):
        self.defs.attack_style = "ranged"
        self.player.cur_x = 3207
        end_time = proj_end_time(PROJ_ARROW, 7)
        delay = proj_hit_delay(end_time)
        self.assertGreater(delay, 1)

        for _ in range(delay):
            await self.cycle.run_cycle()
            self.assertEqual(self.player.hp, 30)
        self.player.player_info_state.set_sequence.assert_called_once_with(602, end_time)
        await self.cycle.run_cycle()
        self.assertEqual(self.player.hp, 27)

    def test_scripted_and_ordinary_projectiles_use_current_levels_and_player_defences(self):
        player, npc, defs = self.player, self.npc, self.defs
        player.cur_x = 3207
        player.stats[STAT_MAGIC] = (60, 0)
        player.varps.get_varbit = lambda bit: int(bit == 5465)
        defs.anim_source = "npcs.toml"
        defs.magic = defs.ranged = 100
        defs.attack_magic, defs.attack_ranged = 8, 16
        defs.magic_strength, defs.ranged_strength = 0, 12
        npc.levels = {"magic": 40, "ranged": 50}
        bonuses = {PARAM_DEFENCE_MAGIC: 7, PARAM_DEFENCE_RANGED: 9}
        effect = EffectInterpreter(self.combat.equipment, player, player.combat, npc, defs, None,
                                   SimpleNamespace(last_ability_name="projectile"), 100)
        for style, hit_type, travel, chance, maximum in (
            ("magic", HitType.MAGIC, PROJ_MAGIC_SPELL, hit_chance(49 * 72, 71 * 71), 5),
            ("ranged", HitType.RANGED, PROJ_ARROW, hit_chance(59 * 80, 45 * 73), 7),
        ):
            landing = 100 + proj_hit_delay(proj_end_time(travel, 7))
            for roll, damage in ((chance - 0.0001, maximum), (chance + 0.0001, 0)):
                with (self.subTest(style=style, roll=roll),
                      patch("api.combat.combat_scripts.combat_nvp.worn_bonuses", return_value=bonuses),
                      patch("random.random", return_value=roll),
                      patch("random.randint", side_effect=lambda low, high: high) as rng):
                    defs.attack_style = style
                    _npc_swing(self.combat.equipment, player, player.combat, npc, defs, 100)
                    defs.attack_style = "melee"
                    effect.run(Projectile(1, travel=travel, hit=Hit(NpcRoll(), style)))
                    effect.run(Hit(Accuracy(Fixed(9), Fixed(2)), style))
                    expected = IncomingHit(npc, damage, landing, hit_type)
                    self.assertEqual(player.combat.incoming_hits, [
                        expected, expected, IncomingHit(npc, 9 if damage else 2, 101, hit_type)])
                    self.assertEqual(rng.call_args_list, [call(0, maximum)] * (2 if damage else 0))
                    player.combat.incoming_hits.clear()

    async def test_delayed_special_cannot_hit_a_respawn(self):
        effect = Mock()
        with patch("api.combat.combat_manager.special_attack_manager.add_combat_xp"):
            _finish_melee_hit(self.combat.equipment, self.player, self.player.combat,
                              self.npc, 13576, 10, delay=2, on_land=effect)
        self.npc_world.despawn(self.npc, 1)
        await self.cycle.run_cycle()
        await self.cycle.run_cycle()
        self.assertIs(self.npc_world.get(1), self.npc)
        self.assertEqual(self.npc.spawn_generation, 1)
        self.assertEqual(self.npc.hp, 10)
        self.assertFalse(self.npc.dead)
        effect.assert_not_called()

    async def test_replacement_npc_cannot_inherit_engagement_or_projectile(self):
        self.defs.attack_style = "ranged"
        self.player.cur_x = 3207
        await self.cycle.run_cycle()
        hit, = self.player.combat.incoming_hits
        self.npc_world.delete(self.npc)
        self.npc_world._next_index = self.npc.index
        replacement = self.npc_world.spawn(42, 3200, 3200, 0)
        self.assertEqual(replacement.index, self.npc.index)
        replacement.hp = replacement.max_hp = 10
        replacement.target_index = self.player.player_index
        replacement.movement_locked = True
        while self.cycle.tick <= hit.land_tick:
            await self.cycle.run_cycle()
        self.assertEqual(self.player.hp, 30)
        self.assertFalse(self.player.combat.engaged_npcs)
        self.assertFalse(self.player.combat.incoming_hits)
        self.assertEqual(replacement.action_delay, 0)

    def test_logout_only_visits_owned_lives_including_inactive_and_reflected_contacts(self):
        from api.combat import npc_targeting
        from api.combat.encounter_targeting import EncounterTargeting
        from api.combat.hit.npc_hit_processor import land_hit

        world, player, npc = self.npc_world, self.player, self.npc
        state = player.combat
        self.defs.retreat_hp = 0
        state.queue_npc_retaliation(npc, player.player_index, 100)
        npc_targeting.process_retaliates(self.combat.server, self.combat.npc_combat, player, state, 101)
        npc_targeting.disengage(state, npc)
        other = world.spawn(42, 3100, 3100, 0)
        other.hp = other.max_hp = 10
        other.targeting = EncounterTargeting()
        land_hit(self.combat.npc_combat, {}, player, state, other, 1)
        self.assertFalse(state.engaged_npcs)
        self.assertIn(state.identity, other.targeting.attackers)
        self.assertIs(npc.aggressive_combat, state.identity)
        world.spawn(42, 3099, 3100, 0)
        with patch.object(npc_targeting, "clear_npc_player_combat",
                          wraps=npc_targeting.clear_npc_player_combat) as clear:
            npc_targeting.disengage_on_logout(world, player)
            npc_targeting.disengage_on_logout(world, player)
            self.assertCountEqual([c.args[0].index for c in clear.call_args_list], [npc.index, other.index])
        self.assertFalse(other.targeting.attackers)
        self.assertIsNone(npc.aggressive_combat)
        self.assertEqual((npc.aggressive_player, npc.attacking_player), (-1, -1))

    def test_logout_skips_replaced_and_respawned_contacts(self):
        from api.combat import npc_targeting

        world, player, npc = self.npc_world, self.player, self.npc
        removed = world.spawn(42, 3202, 3200, 0)
        player.combat.queue_npc_retaliation(removed, 1, 100)
        world.delete(removed)
        world._next_index = removed.index
        fresh = world.spawn(42, 3202, 3200, 0)
        world.despawn(npc, 1)
        world.process_world_main(1)
        world.process_tick()
        other = self.new_player(1)
        for actor in (fresh, npc):
            other.combat.queue_npc_retaliation(actor, 1, 101)
        with patch.object(npc_targeting, "clear_npc_player_combat",
                          wraps=npc_targeting.clear_npc_player_combat) as clear:
            npc_targeting.disengage_on_logout(world, player)
            clear.assert_not_called()
        self.assertFalse(player.combat.engaged_npcs)
        for actor in (fresh, npc):
            self.assertEqual(actor.retaliate_queue, [(other.combat.identity, 102)])

    def test_single_combat_checks_both_lifetimes_and_original_deadlines(self):
        from api.combat.combat_scripts import combat_pvn

        player, npc = self.player, self.npc
        self.start_patch("api.combat.combat_scripts.combat_pvn.in_multiway", return_value=False)
        message = self.start_patch("api.combat.combat_scripts.combat_pvn._msg")
        player.combat.queue_npc_retaliation(npc, 1, 100)
        replacement = self.new_player(1)
        select = combat_pvn._select_target
        self.assertFalse(select(self.combat.npc_combat, replacement, npc, 107))
        message.assert_called_with(replacement, "Someone else is fighting that.")
        self.assertTrue(select(self.combat.npc_combat, replacement, npc, 108))
        _npc_swing(self.combat.equipment, player, player.combat, npc, self.defs, 110)
        self.npc_world.change_type(npc, 43)
        self.assertTrue(select(self.combat.npc_combat, player, npc, 118))
        self.npc_world.despawn(npc, 1)
        self.npc_world.process_world_main(111)
        self.npc_world.process_tick()
        self.assertFalse(select(self.combat.npc_combat, player, npc, 118))
        message.assert_called_with(player, "I'm already under attack.")
        self.assertTrue(select(self.combat.npc_combat, player, npc, 119))

    def test_scripted_attack_can_outlast_a_different_players_target_lock(self):
        from api.combat.npc_targeting import disengage_on_logout

        npc, player = self.npc, self.player
        other = self.new_player(1)
        self.assertTrue(self.combat.engage_npc(npc, player))
        effect = EffectInterpreter(self.combat.equipment, other, other.combat, npc,
                                   self.defs, None, SimpleNamespace(last_ability_name="hit"), 100)
        effect.run(Hit(Fixed(2), "melee"))
        self.assertFalse(other.combat.engaged_npcs)
        disengage_on_logout(self.npc_world, player)
        self.assertIsNone(npc.target_index)
        self.assertEqual(npc.attacking_player, other.player_index)
        self.assertIs(npc.attacking_combat, other.combat.identity)
        disengage_on_logout(self.npc_world, other)
        self.assertEqual(npc.attacking_player, -1)
        self.assertIsNone(npc.attacking_combat)

    def test_bot_clear_releases_its_retaliation_before_slot_return(self):
        from api.cheat import bot

        departing = self.new_player(1900)
        departing.combat.queue_npc_retaliation(self.npc, 1900, 101)
        self.player.combat.queue_npc_retaliation(self.npc, 1, 102)
        self.combat.server.player_registry = Mock()

        def unregister(index):
            self.assertEqual(index, 1900)
            self.assertFalse(departing.logged_in)
            self.assertEqual(self.npc.retaliate_queue, [(self.player.combat.identity, 103)])

        self.combat.server.player_registry.unregister.side_effect = unregister
        with patch.object(self.combat.server, "bots", [departing]), patch.object(bot, "_msg"):
            bot.cmd_botclear(self.player, self.combat.server, [])
            self.assertFalse(self.combat.server.bots)
        self.combat.server.player_registry.unregister.assert_called_once_with(1900)

    def test_departing_player_cannot_disengage_a_replacement_in_the_same_slot(self):
        from api.combat.npc_targeting import disengage_on_logout

        other = self.new_player(1)
        self.assertTrue(self.combat.engage_npc(self.npc, other))
        self.player.combat.queue_npc_retaliation(self.npc, 1, 100)
        other.combat.queue_npc_retaliation(self.npc, 1, 101)
        disengage_on_logout(self.npc_world, self.player)
        self.assertEqual(self.npc.target_index, other.player_index)
        self.assertEqual(self.npc.attacking_player, other.player_index)
        self.assertIs(self.npc.aggressive_combat, other.combat.identity)
        self.assertEqual(self.npc.retaliate_queue, [(other.combat.identity, 102)])
        disengage_on_logout(self.npc_world, other)
        self.assertIsNone(self.npc.target_index)

    async def test_transformation_cancels_melee_and_retaliation_before_landing(self):
        self.prepare_vengeance()
        self.npc.action_delay = 0
        self.combat.equipment.weapon_fx.return_value.speed = 4
        await self.cycle.run_cycle()
        hit, = self.player.combat.incoming_hits
        self.assertEqual((hit.hit_type, hit.damage), (HitType.MELEE, 3))
        self.assertTrue(self.player.combat.player_retaliate_queue)
        self.assertTrue(self.npc_world.change_type(self.npc, 43))
        await self.cycle.run_cycle()
        self.assertEqual(self.player.hp, 30)
        self.assertEqual(self.player.varps.get_varbit(2450), 1)
        self.assertEqual(self.player.action_delay, -1)
        self.assertFalse(self.player.combat.player_retaliate_queue)
        self.assertFalse(self.player.combat.incoming_hits)

    def test_incoming_hit_source_at_landing(self):
        # Distinct rolls identify exactly which hits reached the player.
        for change, landed in (
            ("unchanged", [1, 2, 3, 4, 5]),
            ("transform", [2, 3, 4]),
            ("respawn", [1, 2, 3, 4]),
            ("dead", []), ("zero hp", []), ("delete", []), ("reuse", []),
        ):
            with self.subTest(change=change):
                world = self.combat.server.npc_world = NpcWorld()
                npc = world.spawn(42, 3200, 3200, 0)
                npc.hp = npc.max_hp = 10
                player = self.new_player(1)
                state = player.combat
                for damage, style in enumerate(
                        (HitType.MELEE, HitType.RANGED, HitType.MAGIC, HitType.TYPELESS), 1):
                    state.incoming_hits.append(IncomingHit(npc, damage, 101, style))
                callback = Mock()
                effect = EffectInterpreter(self.combat.equipment, player, state, npc, self.defs,
                                           None, SimpleNamespace(last_ability_name="impact"), 100)
                effect.run(Hit(Fixed(5), "magic", impact=HitImpact(on_hit=callback)))
                self.combat.process_player_combat_queue(player, 100)
                self.assertEqual(len(state.incoming_hits), 5)
                callback.assert_not_called()
                if change == "transform":
                    self.assertTrue(world.change_type(npc, 43))
                elif change == "respawn":
                    world.despawn(npc, 1)
                    world.process_world_main(1)
                    world.process_tick()
                    self.assertIs(world.get(npc.index), npc)
                    self.assertEqual(npc.spawn_generation, 1)
                elif change == "dead":
                    npc.dead = True
                elif change == "zero hp":
                    npc.hp = 0
                elif change in ("delete", "reuse"):
                    world.delete(npc)
                    if change == "reuse":
                        world._next_index = npc.index
                        replacement = world.spawn(42, 3200, 3200, 0)
                        replacement.hp = 10
                        self.assertEqual(replacement.index, npc.index)
                with patch("api.mechanics.toxins.player_poison.try_poison_from_npc") as poison:
                    self.combat.process_player_combat_queue(player, 101)
                    self.combat.process_player_combat_queue(player, 102)
                self.assertEqual([s[1] for s in player.player_info_state.pending_hitsplats], landed)
                self.assertEqual(player.hp, 30 - sum(landed))
                self.assertFalse(state.incoming_hits)
                if change == "unchanged":
                    callback.assert_called_once_with(player, 101)
                    self.assertEqual(poison.call_count, 5)
                else:
                    callback.assert_not_called()
                    poison.assert_not_called()

    def test_projectile_damage_cannot_reflect_to_a_different_form(self):
        self.prepare_vengeance()
        self.player.combat.incoming_hits.append(IncomingHit(self.npc, 4, 101, HitType.RANGED))
        self.assertTrue(self.npc_world.change_type(self.npc, 43))
        self.combat.process_player_combat_queue(self.player, 101)
        self.assertEqual(self.player.hp, 26)
        self.assertEqual(self.player.varps.get_varbit(2450), 0)
        self.assertEqual(self.npc.hp, 10)

    async def test_deleting_projectile_source_before_impact_cancels_damage(self):
        self.defs.attack_style = "ranged"
        self.player.cur_x = 3207
        await self.cycle.run_cycle()
        hit, = self.player.combat.incoming_hits
        self.npc_world.delete(self.npc)
        while self.cycle.tick <= hit.land_tick:
            await self.cycle.run_cycle()
        self.assertEqual(self.player.hp, 30)
        self.assertEqual(self.player.combat.incoming_hits, [])

    async def test_other_players_queued_hit_kills_before_npc_swing(self):
        other = self.new_player(2)
        self.players[2] = other
        other.combat.pending_hits.append(PendingHit(self.npc, 10, 1))
        sequences = []
        self.bus.subscribe_unbound("player_tick", lambda **_: sequences.append(self.npc.anim_id))

        await self.cycle.run_cycle()
        self.assertTrue(self.npc.dead)
        self.assertIs(self.npc.killer_ref(), other)
        self.assertEqual(self.npc.death_ticks, 2)
        self.assertEqual(self.player.combat.incoming_hits, [])
        self.assertEqual(sequences, [601, 601])
        self.assertEqual(self.npc.anim_priority, 0)

        await self.cycle.run_cycle()
        self.assertIs(self.npc_world.get(1), self.npc)
        await self.cycle.run_cycle()
        self.assertIsNone(self.npc_world.get(1))

    def prepare_vengeance(self):
        self.npc.action_delay = 110
        store = VarbitStore()
        store.defs.update({2450: (439, 6, 6), 2451: (439, 7, 7), 4118: (83, 14, 14)})
        self.player.varps = PlayerVarps(store)
        self.player.varps.set_varp(439, 194)

    async def test_incoming_damage_cannot_reflect_or_apply_poison_from_a_new_life(self):
        self.prepare_vengeance()
        self.player.combat.incoming_hits.append(IncomingHit(self.npc, 4, 100))
        self.npc.spawn_generation += 1
        with patch("api.mechanics.toxins.player_poison.try_poison_from_npc") as poison:
            await self.cycle.run_cycle()
        self.assertEqual(self.player.hp, 26)
        self.assertEqual(self.npc.hp, 10)
        poison.assert_not_called()

    async def test_vengeance_survives_blocked_hits_but_one_damage_consumes_it_without_reflection(self):
        self.prepare_vengeance()
        self.player.varps.set_varbit(4118, 1)
        self.player.combat.incoming_hits = [
            IncomingHit(self.npc, 5, 100), IncomingHit(self.npc, 1, 101), IncomingHit(self.npc, 4, 101),
        ]
        await self.cycle.run_cycle()
        self.assertEqual(self.player.varps.get_varbit(2450), 1)
        self.player.varps.set_varbit(4118, 0)
        await self.cycle.run_cycle()
        self.assertEqual(self.player.hp, 25)
        self.assertEqual(self.npc.hp, 10)
        self.assertEqual(self.player.varps.get_varp(439), 130)

    async def reflect_lethal_hit(self):
        self.prepare_vengeance()
        self.npc.hp = 2
        self.player.combat.incoming_hits = [
            IncomingHit(self.npc, 0, 100), IncomingHit(self.npc, 4, 101), IncomingHit(self.npc, 4, 101),
        ]
        await self.cycle.run_cycle()
        self.assertEqual(self.player.varps.get_varbit(2450), 1)
        await self.cycle.run_cycle()
        self.assertEqual(self.player.hp, 26)
        self.assertEqual(self.npc.hp, 0)
        self.assertTrue(self.npc.dead)
        self.assertIs(self.npc.killer_ref(), self.player)
        self.assertEqual(self.npc.death_ticks, 2)
        self.assertEqual(self.player.varps.get_varp(439), 130)

    async def test_vengeance_ignores_misses_then_kills_and_despawns_the_attacker(self):
        await self.reflect_lethal_hit()
        await self.cycle.run_cycle()
        await self.cycle.run_cycle()
        self.assertIsNone(self.npc_world.get(1))

    async def test_logout_during_reflected_death_finishes_without_a_killer(self):
        self.combat.autocast_slot_to_child = {}
        self.combat.server.magic_spell_registry = Mock(combat_spells=lambda: [])
        PvNCombatScript().startup(self.bus, self.combat.server)
        death = Mock()
        self.bus.subscribe_unbound("npc_death", death)
        await self.reflect_lethal_hit()
        self.player.logged_in = False
        self.bus.publish_unbound("session_logout", session=self.player, players=self.players)
        self.players.clear()
        await self.cycle.run_cycle()
        self.assertIs(self.npc_world.get(1), self.npc)
        await self.cycle.run_cycle()
        self.assertIsNone(self.npc_world.get(1))
        death.assert_called_once_with(npc=self.npc, killer_session=None)

    async def test_burn_kill_cannot_credit_a_replacement_in_the_same_slot(self):
        self.npc.hp = 1
        self.npc.regen_clock = 10
        self.npc.action_delay = 110
        self.assertTrue(self.combat.burns.apply(self.player, self.npc, 96))
        death = Mock()
        self.bus.subscribe_unbound("npc_death", death)
        await self.cycle.run_cycle()
        self.assertEqual(self.npc.death_ticks, 2)
        self.players[1] = self.new_player(1)
        await self.cycle.run_cycle()
        death.assert_not_called()
        await self.cycle.run_cycle()
        death.assert_called_once_with(npc=self.npc, killer_session=None)
        self.assertIsNone(self.npc_world.get(1))

    async def test_failed_death_listener_does_not_strand_another_npc(self):
        self.npc_world.spawn(42, 3200, 3201, 0, stationary=True)
        second = self.npc_world.get(2)
        second.hp = second.max_hp = 10
        self.player.combat.pending_hits = [PendingHit(self.npc, 10, 1), PendingHit(second, 10, 1)]
        listener = Mock(side_effect=[RuntimeError("failed listener"), None])
        self.bus.subscribe_unbound("npc_death", listener)
        await self.cycle.run_cycle()
        await self.cycle.run_cycle()
        with self.assertLogs("rsprox.combat", level="ERROR"):
            await self.cycle.run_cycle()
        self.assertEqual(listener.call_count, 2)
        self.assertIsNone(self.npc_world.get(1))
        self.assertIsNone(self.npc_world.get(2))

    async def test_deleted_dying_npc_cannot_drop_or_respawn(self):
        await self.reflect_lethal_hit()
        self.npc_world.delete(self.npc)
        death = Mock()
        self.bus.subscribe_unbound("npc_death", death)
        for _ in range(3):
            await self.cycle.run_cycle()
        death.assert_not_called()
        self.assertFalse(self.npc_world._respawn_queue)

    async def test_delayed_controller_impact_lands_on_its_existing_tick(self):
        self.npc.action_delay = 110
        with patch("engine.game_cycle.process_controllers",
                   side_effect=lambda manager, tick: vorkath_impact(self.player, self.npc, 3, tick)):
            await self.cycle.run_cycle()

        self.assertEqual(self.player.hp, 27)

    async def test_other_players_defend_animation_cannot_override_npc_attack(self):
        other_state = CombatState()
        shown = []

        def player_timer(**_):
            _play_npc_anim(other_state, self.npc, 603, ANIM_PRIO_DEFEND)
            shown.append(self.npc.anim_id)

        self.bus.subscribe_unbound("player_tick", player_timer)
        await self.cycle.run_cycle()
        self.assertEqual(shown, [600])
        self.assertEqual(self.npc.anim_priority, 0)
        _play_npc_anim(other_state, self.npc, 603, ANIM_PRIO_ATTACK)
        self.assertEqual(self.npc.anim_id, 603)

    def test_bot_republishes_current_plane_and_speed_after_failed_frame(self):
        bot = self.new_player(1900)
        bot.idle = 3
        script = BotScript()
        script.server = Mock()
        script.bus = self.bus
        script._last_tick = -1
        info = bot.player_info_state
        info.prepare_tick.side_effect = [ValueError("bad mask"), None]
        with patch.object(script.server, "bots", [bot], create=True), patch("api.cheat.bot._flavour"):
            with self.assertLogs("rsprox.bot", "ERROR"):
                script._on_tick(tick=1)
            self.assertTrue(info._update_failed)
            bot.running = False
            bot.cur_level = 2
            script._on_tick(tick=2)
        self.assertFalse(info._update_failed)
        self.assertEqual((info._cur_level, info._running), (2, False))
        script.server.player_registry.update_position.assert_called_with(1900, 2, 3201, 3200)

    async def test_bot_participates_in_npc_combat_without_entering_player_output(self):
        bot = self.new_player(1900)
        bot.idle = 1
        bot.combat.engage(self.npc)
        self.npc.target_index = bot.player_index
        script = BotScript()
        script.server = SimpleNamespace(
            combat_system=self.combat, player_registry=Mock(), map_loader=None,
        )
        script.bus = self.bus
        script._last_tick = -1
        self.bus.subscribe_unbound("npc_combat_participants", script._add_combatants)
        self.bus.subscribe_unbound("player_tick", script._on_tick)

        with patch.object(script.server, "bots", [bot], create=True), patch("api.cheat.bot._flavour"):
            await self.cycle.run_cycle()

        self.assertEqual(bot.player_info_state.method_calls[:3],
                         [call.clear_pending(), call.set_sequence(602, 0), call.prepare_tick()])
        self.assertEqual([hit.land_tick for hit in bot.combat.incoming_hits], [101])
        self.assertEqual(self.players, {1: self.player})

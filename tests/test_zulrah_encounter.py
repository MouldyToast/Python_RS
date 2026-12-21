"""Tick traces for the shrine encounter, recorded before its BossSpec migration."""

import hashlib
import json
from contextlib import ExitStack
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.bosses.runtime.boss_combat import register
from api.bosses.runtime.effect_interpreter import EffectInterpreter
from api.bosses.runtime.encounter_registry import EncounterRegistry
from api.combat.combat_commons.types import CombatState, PendingHit
from api.combat.combat_scripts.combat_nvp import _npc_swing
from api.instances.instance_manager import InstanceManager
from api.instances.instance_npcs import InstanceNpcs
from content.bosses.vorkath import mechanics as vorkath_mechanics
from content.bosses.vorkath import spec as vorkath_spec
from content.bosses.zulrah import mechanics as zulrah_mechanics
from content.bosses.zulrah import spec as zulrah_spec
from content.bosses.zulrah.instance import LANDING, ZulrahInstanceScript
from engine.game.npc_world import NpcWorld
from engine.interact.interaction_state import InteractionState


class Shrine:
    def __init__(self, patches, rotation):
        self.tick = 0
        self.trace = []
        self.world = NpcWorld()
        self.world.spawn(2042, 2266, 3073, 0, stationary=True)
        self.npc = self.world.get(1)
        self.npc.hp = self.npc.max_hp = 500
        self.player = SimpleNamespace(
            hp=99, logged_in=True, cur_x=2267, cur_z=3076, cur_level=0, username="tester",
            player_index=1, combat=CombatState(), interaction=None,
        )
        self.region = SimpleNamespace(
            to_instance=lambda x, z: (x, z), to_source=lambda x, z: (x, z),
            contains=lambda x, z: 2250 <= x < 2290 and 3060 <= z < 3090,
        )
        self.instance = SimpleNamespace(id=1, region=self.region)
        self.manager = Mock(spec=InstanceManager)
        self.manager.npcs = Mock()
        self.manager._scheduled = []
        self.manager._tick.side_effect = lambda: self.tick
        self.manager.schedule.side_effect = lambda ticks, fn: InstanceManager.schedule(
            self.manager, ticks, fn
        )
        self.manager.session_for_id.side_effect = lambda instance_id: (
            self.instance if instance_id == self.instance.id else None
        )
        self.manager.session_for_player.return_value = self.instance
        self.manager.npcs._world = self.world
        self.manager.npcs._sessions = {self.instance.id: self.instance}
        self.manager.npcs.is_live.side_effect = InstanceNpcs.is_live.__get__(self.manager.npcs)
        self.manager.npcs.instance_id.return_value = 1
        self.manager.npcs.members.return_value = [self.npc]
        self.manager.npcs.spawn_at.side_effect = self.spawn
        self.manager.npcs.remove.side_effect = self.remove
        self.manager._reconcile_occupants = Mock()
        self.manager._tick_timed = Mock()
        self.manager.sessions = {}

        def place_loc(*args):
            self.record("cloud", *args)
            return SimpleNamespace(remove=lambda: self.record("remove_cloud", *args))

        loc_world = SimpleNamespace(place_loc=place_loc)
        combat = SimpleNamespace(
            equipment=None, engage_npc=Mock(), npc_combat=dict.fromkeys(zulrah_mechanics.FORMS.values(), object()),
        )
        self.server = SimpleNamespace(
            npc_world=self.world, loc_world=loc_world, combat_system=combat,
            entity_defs=SimpleNamespace(npcs={}),
        )
        registry = EncounterRegistry()
        for module in (
            "api.bosses.runtime.boss_combat", "api.bosses.runtime.instance_encounter",
            "api.bosses.runtime.encounter_registry", _npc_swing.__module__,
        ):
            patches.enter_context(patch(f"{module}.encounter_registry", registry))
        self.registry = registry
        register(None, zulrah_spec.spec, "zulrah", npc_ids=zulrah_spec.npc_ids)
        patches.enter_context(patch.object(zulrah_mechanics, "random", return_value=0.6))
        patches.enter_context(patch.object(zulrah_mechanics, "randrange", return_value=0))
        patches.enter_context(patch.object(zulrah_mechanics, "randint", side_effect=lambda low, high: low))
        patches.enter_context(patch.object(zulrah_mechanics, "has_line_of_walk", return_value=False))
        patches.enter_context(patch.object(zulrah_mechanics, "clear_route"))
        patches.enter_context(patch.object(zulrah_mechanics, "delay"))
        self.player.player_info_state = Mock()
        patches.enter_context(patch.object(zulrah_mechanics, "has_line_of_sight",
                                          side_effect=self.line_of_sight))
        patches.enter_context(patch.object(zulrah_mechanics, "try_venom",
                                          side_effect=lambda *_: self.record("venom")))
        for module in (zulrah_mechanics.__name__, EffectInterpreter.__module__):
            patches.enter_context(patch(f"{module}._synth_sound", side_effect=self.sound))
        patches.enter_context(patch.object(zulrah_mechanics, "_send_proj_anim",
                                          side_effect=self.hazard_projectile))
        patches.enter_context(patch(f"{EffectInterpreter.__module__}.send_npc_projectile",
                                    side_effect=self.attack_projectile))
        patches.enter_context(patch(f"{EffectInterpreter.__module__}._play_npc_anim",
                                    side_effect=lambda st, npc, seq, *_, **kw:
                                    setattr(npc, "anim_id", seq)))
        patches.enter_context(patch(f"{EffectInterpreter.__module__}._play_player_anim"))
        patches.enter_context(patch("api.combat.combat_commons.defend_anim_data.player_block_anim"))
        patches.enter_context(patch.object(EffectInterpreter, "_evaluate_damage",
                                          side_effect=lambda _, style: (23, "fixed test roll")))
        picks = iter((rotation, (rotation + 1) % 4))
        self.reselected_at = None

        def pick():
            chosen = next(picks)
            if self.tick:
                self.reselected_at = self.tick
            self.record("rotation", chosen)
            return chosen

        self.fight = zulrah_mechanics.ZulrahFight(
            self.manager, self.server, self.instance, self.player, self.npc, pick
        )

    def record(self, kind, *values):
        self.trace.append((self.tick, kind, *values))

    def sound(self, player, synth, delay=0):
        self.record("sound", synth, delay)

    def line_of_sight(self, *args):
        if self.tick % 7 == 0:
            self.record("blocked")
            return False
        return True

    def hazard_projectile(self, player, graphic, travel, end, *args):
        self.record("hazard", graphic, travel, end, *args)

    def attack_projectile(self, player, npc, graphic, travel, **_):
        end = travel[2] + travel[4]
        self.record("attack", graphic, travel, end)
        return end

    def spawn(self, instance, type_id, x, z):
        npc = self.world.spawn(type_id, x, z, 0, stationary=True)
        self.record("snakeling", type_id, x, z)
        self.manager.npcs.members.return_value.append(npc)
        return npc

    def remove(self, instance, npc):
        self.manager.npcs.members.return_value.remove(npc)
        self.world.delete(npc)
        self.record("remove_npc", npc.type_id)

    def step(self):
        self.tick += 1
        self.server.tick = self.tick
        self.npc.anim_id = None
        InstanceManager.tick_reclaim(self.manager, self.tick)
        for hit in self.player.combat.incoming_hits:
            self.record("hit", hit.hit_type, hit.damage, hit.land_tick)
        self.player.combat.incoming_hits.clear()
        encounter = self.registry.current(self.npc)
        self.record("npc", self.npc.type_id, self.npc.cur_x, self.npc.cur_z,
                    self.npc.anim_id, self.npc.face_index,
                    encounter.invulnerable if encounter else False)


class ZulrahRotationTest(unittest.TestCase):
    def test_dive_drops_only_the_boss_approach_and_delays_in_flight_hits(self):
        with ExitStack() as patches:
            shrine = Shrine(patches, 0)
            shrine.fight.start()
            player, boss = shrine.player, shrine.npc
            player.interaction = InteractionState("npc", 2, "npc_op2", boss.type_id, pathing_target=boss)
            player.target_x, player.target_z = boss.cur_x, boss.cur_z
            player.combat.target_index = boss.index
            player.combat.cast_spell = 172
            hit = PendingHit(boss, 3, 1)
            player.combat.pending_hits.append(hit)
            shrine.fight.dive()
            self.assertIsNone(player.interaction)
            self.assertIsNone(player.combat.target_index)
            self.assertIsNone(player.combat.cast_spell)
            self.assertEqual((player.target_x, player.target_z), (-1, -1))
            self.assertEqual(player.combat.pending_hits, [hit])
            self.assertEqual(hit.delay, 7)

            other = InteractionState("npc", 2, "npc_op2", 1, pathing_target=object())
            player.interaction = other
            player.target_x, player.target_z = 2264, 3071
            shrine.fight.dive()
            self.assertIs(player.interaction, other)
            self.assertEqual((player.target_x, player.target_z), (2264, 3071))

    def test_rotations_match_pre_migration_tick_traces(self):
        # Full event streams from 14d5ab8c, ending 20 ticks after reselection.
        baseline = (
            "2f21f7caecc11b49fb7e6812c508afcf6663208675bed5af3d3f8e5dfdb9a451",
            "2eec413c6d0cf57567ee22064bd85238e745cbb690097229018b65ad7004dd4e",
            "e4045e211aa2f70e1d11d9f4d64e78e24261485d7f42b37ee878b0168b382f3f",
            "82e062f1dce14b8752753845b0d47746c5836aba7481612a02cc26ce9e04a39d",
        )
        for rotation in range(4):
            with self.subTest(rotation=rotation), ExitStack() as patches:
                shrine = Shrine(patches, rotation)
                shrine.fight.start()
                self.assertTrue(shrine.registry.current(shrine.npc).invulnerable)
                while shrine.reselected_at is None or shrine.tick < shrine.reselected_at + 20:
                    shrine.step()
                    self.assertLess(shrine.tick, 500)
                opening_states = [event[-1] for event in shrine.trace if event[1] == "npc"]
                self.assertEqual(opening_states[:4], [True, True, True, False])
                first_hazard = next(event for event in shrine.trace if event[1] == "hazard")
                self.assertEqual(first_hazard[:5],
                                 (11, "hazard", 1045, (368, 20, 40, 0, 50, 0, 0), 90))
                attacks = [event for event in shrine.trace if event[1] == "attack"]
                self.assertEqual({event[2] for event in attacks}, {1044, 1046})
                for tick, _, _, travel, end in attacks:
                    self.assertEqual(travel[:3], (368, 48, 40))
                    self.assertEqual(end, 90)
                    self.assertTrue(any(event[:2] == (tick, "hit") and event[-1] == tick + 3
                                        for event in shrine.trace))
                self.assertTrue(any(event[1] == "blocked" for event in shrine.trace))
                digest = hashlib.sha256(json.dumps(shrine.trace).encode()).hexdigest()
                self.assertEqual(digest, baseline[rotation])

    def test_instance_entry_waits_for_movement_and_starts_once(self):
        with ExitStack() as patches:
            shrine = Shrine(patches, 0)
            manager = shrine.manager
            manager.entry_failure.return_value = None
            manager.session_for_player.return_value = None
            shrine.instance.is_expired = lambda tick: False
            manager.sessions[shrine.instance.id] = shrine.instance
            manager.schedule_in_region.side_effect = InstanceManager.schedule_in_region.__get__(manager)
            manager.create.return_value = ("created", shrine.instance, (*LANDING, 0))
            manager.npcs.spawn.return_value = shrine.npc
            manager.finalize_entry = Mock(side_effect=lambda *_: setattr(
                manager.session_for_player, "return_value", shrine.instance
            ))

            def telejump(player, x, z, level):
                player.cur_x, player.cur_z, player.cur_level = x, z, level

            manager._telejump = Mock(side_effect=telejump)
            script = ZulrahInstanceScript()
            script.manager, script.server = manager, shrine.server
            shrine.server.persistence_registry = Mock()
            script.configure(Mock(), shrine.server)
            script.on_enter_object(shrine.player)
            shrine.step()
            manager.npcs.spawn.assert_not_called()

            shrine.player.cur_z += 1
            shrine.step()
            manager.npcs.spawn.assert_called_once_with(
                shrine.instance, 2042, 2266, 3073
            )
            self.assertEqual(shrine.npc.anim_id, 5071)
            fight = script.fights[shrine.instance.id]
            queue_size = len(manager._scheduled)
            fight.start()
            _npc_swing(None, shrine.player, shrine.player.combat, shrine.npc, None, shrine.tick)
            self.assertEqual(len(manager._scheduled), queue_size)

            for _ in range(11):
                shrine.step()
            self.assertEqual(sum(row[:2] == (13, "hazard") for row in shrine.trace), 2)
            script._ended("zulrah", shrine.instance.id)
            self.assertTrue(fight.closed)
            self.assertIsNone(shrine.registry.current(shrine.npc))

    def test_old_snakeling_cleanup_cannot_delete_a_respawn(self):
        with ExitStack() as patches:
            shrine = Shrine(patches, 0)
            shrine.fight.start()
            shrine.fight.snakeling(2266, 3074)
            add = shrine.manager.npcs.members(1)[-1]
            shrine.world.despawn(add, 1)
            shrine.world.pre_tick(1)
            shrine.world.process_tick()
            shrine.fight.close()
            self.assertIs(shrine.world.get(add.index), add)

    def test_cloud_failure_does_not_strand_hazards_or_respawn(self):
        with ExitStack() as patches:
            shrine = Shrine(patches, 0)
            fight, npc, world = shrine.fight, shrine.npc, shrine.world
            fight.start()
            fight.cloud(2266, 3074)
            fight.cloud(2268, 3074)
            fight.snakeling(2266, 3074)
            (_, broken), (_, other) = fight.clouds.values()
            broken.remove = Mock(side_effect=RuntimeError("cloud failure"))
            other.remove = Mock()
            life = npc.life_id
            with self.assertLogs("rsprox", level="ERROR") as logs:
                world.despawn(npc, 2)
            self.assertIn("cloud failure", logs.output[0])
            other.remove.assert_called_once_with()
            self.assertFalse(fight.clouds or fight.snakelings or world.npcs)
            self.assertIsNone(shrine.registry.current(npc))
            self.assertFalse(world._zone_index or world._region_index)
            world.pre_tick(1)
            world.process_tick()
            self.assertFalse(world.npcs)
            world.pre_tick(2)
            world.process_tick()
            self.assertIs(world.get(npc.index), npc)
            self.assertNotEqual(npc.life_id, life)
            self.assertFalse(world._respawn_queue)

    def test_close_can_cancel_respawn_and_reuse_slot(self):
        with ExitStack() as patches:
            shrine = Shrine(patches, 0)
            shrine.fight.start()
            npc, world = shrine.npc, shrine.world

            def replace():
                world.delete(npc)
                world._next_index = npc.index
                world.spawn(239, 6400, 6400, 0)

            shrine.fight.run._on_close = replace
            world.despawn(npc, 1)
            world.pre_tick(1)
            world.process_tick()
            replacement = world.get(npc.index)
            self.assertEqual(replacement.type_id, 239)
            self.assertEqual(list(world.npcs_in_range(6400, 6400, 0)), [replacement])
            self.assertFalse(world._respawn_queue)

    def test_close_failure_does_not_interrupt_death(self):
        from api.combat.death.npc_death import start_death

        with ExitStack() as patches:
            shrine = Shrine(patches, 0)
            shrine.fight.start()
            npc = shrine.npc
            npc.target_index = 1
            shrine.fight.run._on_close = Mock(side_effect=RuntimeError("close failed"))
            with self.assertLogs("rsprox", level="ERROR"):
                start_death({42: 3}, None, None, npc, SimpleNamespace(death_anim=42))
            self.assertIsNone(shrine.registry.current(npc))
            self.assertIsNone(npc.target_index)
            self.assertEqual((npc.anim_id, npc.death_ticks), (42, 3))
            shrine.world.delete(npc)
            shrine.fight.run._on_close.assert_called_once_with()

    def test_world_removal_closes_the_run_before_slot_reuse(self):
        for action in ("despawn", "delete"):
            with self.subTest(action=action), ExitStack() as patches:
                shrine = Shrine(patches, 0)
                shrine.fight.start()
                for _ in range(93):
                    shrine.step()
                npc, world = shrine.npc, shrine.world
                life = npc.life_id
                old = shrine.registry.current(npc)
                old.invulnerable = True
                old.damage_scale = 0.25
                self.assertTrue(shrine.fight.clouds and shrine.fight.snakelings)
                if action == "despawn":
                    world.despawn(npc, 1)
                else:
                    world.delete(npc)
                self.assertIsNone(shrine.registry.current(npc))
                self.assertTrue(shrine.fight.closed)
                self.assertFalse(shrine.fight.clouds)
                self.assertFalse(shrine.fight.snakelings)
                world.pre_tick(1)
                world.process_tick()
                if action == "delete":
                    self.assertIsNone(world.get(npc.index))
                    continue
                self.assertIs(world.get(npc.index), npc)
                self.assertNotEqual(npc.life_id, life)
                self.assertFalse(npc.movement_locked)
                new = shrine.registry.of(npc, shrine.registry.lookup(npc.type_id))
                self.assertIsNot(old, new)
                self.assertFalse(new.invulnerable)
                self.assertEqual(new.damage_scale, 1.0)
                count = len(shrine.trace)
                for _ in range(80):
                    shrine.step()
                self.assertIs(shrine.registry.current(npc), new)
                self.assertTrue(all(row[1] == "npc" for row in shrine.trace[count:]))

    def test_invalidated_encounter_cancels_hazards_and_resumption(self):
        for reason in ("player_death", "dying", "logout", "exit", "boss_death", "despawn", "replaced"):
            with self.subTest(reason=reason), ExitStack() as patches:
                shrine = Shrine(patches, 0)
                fight = shrine.fight
                fight.start()
                for _ in range(93):
                    shrine.step()

                self.assertTrue(fight.clouds)
                self.assertTrue(fight.snakelings)
                if reason == "player_death":
                    shrine.player.hp = 0
                elif reason == "dying":
                    shrine.player.combat.dying_ticks = 1
                elif reason == "logout":
                    shrine.player.logged_in = False
                elif reason == "exit":
                    shrine.player.cur_x = 2200
                elif reason == "boss_death":
                    shrine.npc.hp = 0
                elif reason == "despawn":
                    shrine.world.npcs.pop(shrine.npc.index)
                else:
                    shrine.registry.remove_current(shrine.registry.current(shrine.npc))
                    entry = shrine.registry.lookup(shrine.npc.type_id)
                    replacement = shrine.registry.of(shrine.npc, entry)
                    replacement.invulnerable = True

                count = len(shrine.trace)
                for _ in range(80):
                    shrine.step()
                self.assertTrue(fight.closed)
                self.assertEqual(shrine.manager.npcs.members(1), [shrine.npc])
                events = [row[1] for row in shrine.trace[count:] if row[1] != "npc"]
                self.assertCountEqual(events, ["remove_cloud", "remove_npc", "remove_npc"])
                count = len(shrine.trace)
                fight.close()
                self.assertEqual(len(shrine.trace), count)
                if reason == "replaced":
                    self.assertIs(shrine.registry.current(shrine.npc), replacement)
                    self.assertTrue(replacement.invulnerable)

    def test_vorkath_forced_specials_keep_the_swing_cadence(self):
        with ExitStack() as patches:
            shrine = Shrine(patches, 0)
            npc, player = shrine.npc, shrine.player
            npc.type_id = 8061
            register(None, vorkath_spec.spec, "vorkath", npc_ids=vorkath_spec.npc_ids)
            spec_entry = shrine.registry.lookup(npc.type_id)
            encounter = shrine.registry.of(npc, spec_entry)
            mechanics = Mock()
            patches.enter_context(patch.object(vorkath_mechanics, "_instance_special",
                                              return_value=mechanics))
            patches.enter_context(patch.object(vorkath_mechanics.random, "choice",
                                              return_value=True))
            original_run = EffectInterpreter.run

            def run_special_only(engine, effect):
                if effect is vorkath_spec.spec.abilities["special"]:
                    original_run(engine, effect)

            patches.enter_context(patch.object(EffectInterpreter, "run",
                                              autospec=True, side_effect=run_special_only))
            for swing in range(14):
                tick = 1 + swing * 5
                _npc_swing(None, player, player.combat, npc, None, tick)
                self.assertEqual(npc.action_delay, tick + 5)
                if swing == 6:
                    self.assertEqual(encounter.last_ability_name, "special")
                    self.assertEqual(encounter.current_phase_name, "ice_next")
                    mechanics.acid_barrage.assert_called_once()
                elif swing == 13:
                    self.assertEqual(encounter.last_ability_name, "special")
                    self.assertEqual(encounter.current_phase_name, "acid_next")
                    mechanics.ice_and_spawn.assert_called_once()
                else:
                    self.assertNotEqual(encounter.last_ability_name, "special")

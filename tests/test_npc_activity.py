from engine.world import current_world
import random
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from api.combat.combat_commons.types import CombatState, PendingHit
from api.instances.instance_region import InstanceRegion
from api.npc.npc_info import NpcInfoState
from engine.game.npc_display import show_headbar, show_hitmark
from engine.game.npc_updates import NpcUpdateSnapshot
from engine.game.npc_world import NpcWorld, drain_npc_level, freeze_npc
from engine.game.player_queue import queue_action
from engine.interact.interaction_state import NpcTarget


def player(x, z, level=0):
    return SimpleNamespace(cur_x=x, cur_z=z, cur_level=level, logged_in=True,
                           combat=CombatState(), npc_info_state=NpcInfoState())


class NpcActivityTests(unittest.TestCase):
    def setUp(self):
        self.world = NpcWorld()
        self.npc = self.world.spawn(42, 64, 64, 0, stationary=True)

    def turn(self, *players):
        self.world.process_world_main(self.world.tick + 1)
        self.world.process_tick(players)
        active = list(self.world._active_npcs)
        self.world.post_tick()
        return active

    def test_regions_overlap_split_disconnect_and_rejoin(self):
        a, b = player(63, 63), player(64, 64)
        self.world.spawn(43, 128, 128, 0, stationary=True)
        self.world.spawn(44, 63, 63, 1, stationary=True)
        self.assertEqual(self.turn(a, b), [1, 2])
        b.cur_level = 1
        self.assertEqual(self.turn(a, b), [1, 3])
        a.cur_x, a.cur_z = 192, 64
        self.assertEqual(self.turn(a, b), [2, 3])
        b.logged_in = False
        self.assertEqual(self.turn(a, b), [2])
        b._logout_reason = 'empty_read'
        self.assertEqual(self.turn(a, b), [2, 3])
        self.assertEqual(self.turn(), [])
        self.assertEqual(self.turn(player(64, 64)), [1, 2])

    def test_all_moves_and_replacements_match_live_registry(self):
        rng = random.Random(122)
        w = self.world
        for _ in range(20):
            w.spawn(43, 63, 63, 0, stationary=True)
        for i in range(180):
            n = rng.choice(list(w.npcs.values()))
            if i % 5 == 0:
                w.delete(n)
                w._next_index = n.index
                w.spawn(44, 63, 63, 0, stationary=True)
                w.delete(n)
                w.telejump(n, 500, 500)
            elif i % 5 == 1:
                w.telejump(n, rng.randrange(256), rng.randrange(256), level=i % 4)
            elif i % 5 == 2:
                w.step_npc(n, 1, 1)
            elif i % 5 == 3:
                w.exact_move(n, n.cur_x + 64, n.cur_z)
            else:
                w.teleport_in_view(n, 63, 64)
            p = player(rng.randrange(256), rng.randrange(256), i % 4)
            expected = sorted(n.index for n in w.npcs.values()
                              if n.level == p.cur_level and abs((n.cur_x >> 6) - (p.cur_x >> 6)) <= 1
                              and abs((n.cur_z >> 6) - (p.cur_z >> 6)) <= 1)
            self.assertEqual(self.turn(p), expected)
            for shift, index in ((3, w._zone_index), (6, w._region_index)):
                buckets = {}
                for n in w.npcs.values():
                    key = n.cur_x >> shift, n.cur_z >> shift, n.level
                    buckets.setdefault(key, set()).add(n.index)
                self.assertEqual(index, buckets)

    def test_idle_sleep_does_not_catch_up_wander_or_scan(self):
        class NoScan(dict):
            def values(self):
                raise AssertionError('scanned sleeping actors')

            items = __iter__ = values

        self.npc.wander_radius = 5
        self.turn()
        self.world.npcs = NoScan(self.world.npcs)
        self.world._region_index = NoScan(self.world._region_index)
        with (patch('engine.game.npc_world.random.random', return_value=0) as roll,
              patch('engine.game.npc_world.random.choice', return_value=(1, 0))):
            for _ in range(5):
                self.turn()
            self.turn(player(64, 64))
            roll.assert_called_once()
            self.assertEqual(self.npc.cur_x, 65)

    def test_deferred_route_freeze_and_cancel(self):
        n, w = self.npc, self.world
        self.turn()
        queue_action(w, 2, lambda _: n.route_to_player(player(66, 64)))
        self.assertEqual(self.turn(), [])
        self.assertEqual(self.turn(), [1])
        self.assertIsNone(n.route_destination)
        n.route_to_player(player(66, 64))
        n.route_destination = None
        self.assertEqual(self.turn(), [])
        self.assertTrue(freeze_npc(n, 2, w.tick))
        self.assertEqual(self.turn(), [1])
        self.assertEqual(self.turn(), [])

    def test_retaliation_and_reused_slot(self):
        w, n = self.world, self.npc
        self.turn()
        combat = CombatState()
        combat.queue_npc_retaliation(n, 7, 1)
        self.assertEqual(self.turn(), [1])
        n.retaliate_queue.clear()
        self.assertEqual(self.turn(), [])
        combat.queue_npc_retaliation(n, 7, 3)
        w.delete(n)
        w._next_index = n.index
        other = w.spawn(45, 64, 64, 0, stationary=True)
        self.assertEqual(self.turn(), [])
        self.assertEqual(list(combat.live_engagements(w)), [])
        self.assertIs(w.get(1), other)

    def test_late_registration_snapshot_and_removed_life(self):
        w = self.world
        p = player(64, 64)
        w.process_tick([p])
        late = w.spawn(43, 65, 64, 0)
        gone = w.spawn(44, 66, 64, 0)
        w.delete(gone)
        late.say_text = 'hello'
        self.assertEqual(late.regen_clock, 0)
        snapshot = w.prepare_updates([(64, 64, 0, 15)])
        full = NpcUpdateSnapshot(w.npcs, w._zone_index)
        w.post_tick()
        self.assertIsNone(snapshot.get(gone.index))
        self.assertEqual(snapshot.get(late.index).say_text, 'hello')
        self.assertIsNone(late.say_text)
        self.assertEqual(p.npc_info_state.encode_tick(64, 64, 0, snapshot, pending=[]),
                         p.npc_info_state.encode_tick(64, 64, 0, full, pending=[]))
        self.assertEqual(self.turn(p), [1, 2])

    def test_offscreen_updates_clear_once_even_after_mechanics(self):
        from api.player_output.output import _play_npc_anim

        n, w = self.npc, self.world
        self.turn()
        w.process_tick()
        _play_npc_anim(None, n, 123, 2)
        n.face_tile(63, 64)
        show_hitmark(n, 1, 2)
        show_headbar(n, 0, 12)
        with patch.object(n, 'clear_tick_state', wraps=n.clear_tick_state) as clear:
            w.post_tick()
            clear.assert_called_once()
        self.assertEqual(n.render_sequence[1], 123)
        self.assertFalse(w.prepare_updates([(64, 64, 0, 15)]).get(1).extended)

    def test_sea_anchor_unaligned_deck_and_remote_pet(self):
        w = self.world
        p = player(7000, 300, 1)
        p.worldentity_ride = (1, 2000, 2000, 2)
        p._pet = SimpleNamespace(target=NpcTarget(self.npc))
        w.spawn(43, 2001, 2001, 2)
        deck = InstanceRegion(1, 0, 6432, 32, 0, 0, 0, 64, 64)
        boat = SimpleNamespace(state=SimpleNamespace(fine_x=2000 << 7, fine_z=2000 << 7,
                                                     level=2), region=deck)
        w.spawn(44, 6495, 95, 3, stationary=True)
        w.spawn(45, 6496, 95, 3, stationary=True)
        w.spawn(46, 7000, 300, 1)
        with patch('api.sailing.boat_manager.live_boats', return_value=[boat]):
            self.assertEqual(self.turn(p), [1, 2, 3, 5])
            boat.state.level = 0
            p._pet.target = None
            self.assertEqual(self.turn(p), [2, 5])

    def test_first_hit_and_stat_drain_after_sleep_match_continuous_turns(self):
        from api.combat.hit.npc_hit_processor import land_hit

        w, n = self.world, self.npc
        control = NpcWorld()
        awake = control.spawn(42, 64, 64, 0, stationary=True)
        defs = SimpleNamespace(attack=10)
        w.npc_combat = control.npc_combat = {42: defs}
        for npc in (n, awake):
            npc.hp = npc.max_hp = 10
        for turn in range(750):
            if turn in (202, 610):
                for npc in (n, awake):
                    land_hit(w.npc_combat, {}, None, None, npc, 2, toxin_hitmark=66)
                    drain_npc_level(npc, defs, 'attack', 2)
            # Multiple NPC turns can share the same map clock.
            w.process_world_main(turn // 2)
            control.process_world_main(turn // 2)
            w.process_tick()
            control.process_tick([player(64, 64)])
            self.assertEqual((n.hp, n.levels), (awake.hp, awake.levels))
            if w._active_npcs:
                self.assertEqual(n.regen_clock, awake.regen_clock)
            if turn in (201, 304, 609):
                self.assertFalse(w._active_npcs)
            if turn == 202:
                self.assertEqual((n.hp, n.levels, n.regen_clock), (9, {'attack': 9}, 100))
            w.post_tick()
            control.post_tick()

    def test_pending_effects_and_inflight_hits_remain_owned_by_their_queues(self):
        from api.combat.combat import CombatSystem
        from api.mechanics.toxins.npc_burns import NpcBurns
        from api.mechanics.toxins.npc_poison import NpcToxins

        n, w = self.npc, self.world
        p = player(3000, 3000)
        n.hp = n.max_hp = 20
        combat = SimpleNamespace(server=SimpleNamespace(bots=[]), burns=NpcBurns(), npc_toxins=NpcToxins())

        def select(sessions):
            w.process_tick(sessions, CombatSystem.pending_npcs(combat, sessions))
            w.post_tick()
            return list(w._active_npcs)

        self.assertEqual(select([p]), [])
        hit = PendingHit(n, 2, 4)
        p.combat.pending_hits.append(hit)
        self.assertEqual(select([p]), [1])
        self.assertEqual(hit.delay, 4)
        p.combat.pending_hits.clear()
        self.assertEqual(select([p]), [])
        bot = player(64, 64)
        with patch.object(combat.server, "bots", [bot]):
            self.assertEqual(select([p]), [])
            bot.combat.pending_hits.append(hit)
            self.assertEqual(select([p]), [1])
            self.assertEqual(select([]), [])
        self.assertTrue(combat.burns.apply(p, n, 10))
        self.assertEqual(select([]), [1])
        self.assertEqual(combat.burns.consume(n), 10)
        self.assertEqual(select([]), [])
        self.assertTrue(combat.npc_toxins.apply(n, p, 12, 10))
        self.assertEqual(select([]), [1])
        p.combat.pending_hits.append(hit)
        w.despawn(n, 2)
        w.process_world_main(2)
        self.assertEqual(select([p]), [])
        self.assertIs(w.get(1), n)
        self.assertFalse(hit.targets(n))
        self.assertEqual((w.tick, n.spawn_generation), (2, 1))

    def test_unobserved_death_and_respawn_without_intermediate_sync(self):
        from api.combat.death.npc_death import start_death

        n, w = self.npc, self.world
        target = NpcTarget(n)
        self.turn()
        start_death({123: 2}, None, None, n, SimpleNamespace(death_anim=123))
        self.assertEqual(w.process_tick(), [])
        self.assertEqual(w.process_tick(), [n])
        w.despawn(n, 2)
        self.assertFalse(w._region_index)
        self.assertFalse(w._zone_index)
        self.turn()
        self.assertIsNone(w.get(1))
        self.assertEqual(self.turn(), [])
        self.assertIsNone(target.resolve(w))
        self.assertIs(w.get(1), n)
        self.assertFalse(n.has_extended_info())
        self.assertIsNone(n.render_sequence)
        self.assertEqual((w.tick, n.spawn_generation), (3, 1))

    def test_extended_views_and_live_queries_are_independent(self):
        n, w = self.npc, self.world
        p = player(188, 188)
        p.cur_x = 192
        w.telejump(n, 68, 64)
        self.assertEqual(self.turn(p), [])
        self.assertEqual(w.npcs_in_range(68, 64, 0), [n])
        p.npc_info_state.render_distance = 124
        self.assertEqual(self.turn(p), [1])
        self.assertIsNotNone(w.prepare_updates([(192, 188, 0, 124)]).get(1))

    def test_active_encounter_is_local_to_its_world(self):

        other = NpcWorld()
        other.spawn(42, 64, 64, 0, stationary=True)
        with patch.dict(current_world().encounters._encounters, {1: SimpleNamespace(npc=self.npc)}):
            self.assertEqual(self.turn(), [1])
            other.process_tick()
            self.assertFalse(other._active_npcs)
        self.assertEqual(self.turn(), [])

    def test_rejected_registration_and_step_cannot_corrupt_indexes(self):
        w, n = self.world, self.npc
        with self.assertRaises(ValueError):
            NpcWorld()._register(n)
        with self.assertRaises(KeyError):
            w.step_npc(n, 2, 0)
        self.assertEqual((n.cur_x, n.cur_z), (64, 64))
        self.assertEqual(w._region_index, {(1, 1, 0): {1}})
        self.assertEqual(w._zone_index, {(8, 8, 0): {1}})

    def test_chase_and_escape_continue_outside_observer_regions(self):
        from api.combat.combat_scripts.combat_nvp import npc_combat_tick
        from api.combat.npc_targeting import engage, start_escape
        from engine.routefinder.collision_map import CollisionFlagMap

        w, n = self.world, self.npc
        w.collision = CollisionFlagMap()
        for x in range(60, 70):
            for z in range(60, 70):
                w.collision.set(x, z, 0, 0)
        self.turn()
        p = player(67, 64)
        p.player_index = 1900
        defs = SimpleNamespace(attackrate=4, hitpoints=10, attack_style='melee', attack_range=1)
        combat = {42: defs}
        server = SimpleNamespace(npc_world=w)
        engage(combat, p, p.combat, n, defs, 100)

        def tick(clock):
            w.process_world_main(clock)
            w.process_tick()
            self.assertIn(n.index, w._active_npcs)
            npc_combat_tick(server, None, combat, p, p.combat, clock)
            w.post_tick()

        tick(101)
        self.assertEqual((n.cur_x, n.cur_z), (65, 64))
        start_escape(p, p.combat, n)
        tick(102)
        self.assertEqual((n.cur_x, n.cur_z), (64, 63))
        p.cur_level = 1
        tick(103)
        self.assertFalse(n.escaping)
        self.assertFalse(p.combat.engaged_npcs)
        self.turn()
        self.turn()
        self.assertEqual(self.turn(), [])

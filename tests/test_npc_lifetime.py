import unittest
from types import SimpleNamespace
from unittest.mock import patch

from api.npc.npc_info import NpcInfoState

from engine.game.npc_world import NpcWorld
from engine.interact.interaction_state import NpcTarget


class NpcLifetimeTests(unittest.TestCase):
    def setUp(self):
        self.world = NpcWorld()

    def spawn(self, x):
        return self.world.spawn(2790, x, 3200, 0, stationary=True)

    def test_form_change_preserves_life_and_invalidates_old_targets_and_views(self):
        npc = self.spawn(3200)
        definition = SimpleNamespace(name="New form", size=1)
        self.world.entity_defs = SimpleNamespace(npcs={11702: definition})
        life = npc.life_id
        target = NpcTarget(npc)
        observer = NpcInfoState()
        observer.browser_replacements = {}
        views = [(3200, 3200, 0, observer.render_distance)]
        observer.encode_tick(3200, 3200, 0, self.world.prepare_updates(views), browser_tick=1)
        self.assertTrue(observer.tracks(npc))
        self.assertTrue(self.world.change_type(npc, 11702))
        self.assertIs(npc.defn, definition)
        self.assertEqual(npc.life_id, life)
        self.assertIsNone(target.resolve(self.world))
        self.assertFalse(observer.tracks(npc))
        observer.encode_tick(3200, 3200, 0, self.world.prepare_updates(views), browser_tick=2)
        self.assertEqual(observer.browser_replacements, {2: [npc.index]})
        self.assertTrue(observer.tracks(npc))

    def test_wrap_excludes_terminator_live_and_queued_slots(self):
        world = self.world
        live = self.spawn(3200)
        returning = self.spawn(3201)
        world.despawn(returning, 2)
        world._next_index = 0xfffe
        self.assertEqual(self.spawn(3202).index, 0xfffe)
        self.assertEqual(self.spawn(3203).index, 3)
        world.process_world_main(2)
        world.process_tick()
        self.assertIs(world.get(1), live)
        self.assertIs(world.get(2), returning)
        self.assertEqual(len(world.npcs_in_range(3200, 3200, 0)), 4)

    def test_delete_releases_only_the_reserved_owner_and_cancels_return(self):
        world = self.world
        with patch("engine.game.npc_world.MAX_NPC_INDEX", 1):
            old = self.spawn(3200)
            target = NpcTarget(old)
            world.despawn(old, 1)
            with self.assertLogs("rsprox.npcworld", level="WARNING"):
                self.assertIsNone(self.spawn(3300))
            world.delete(old)
            fresh = self.spawn(3300)
            self.assertEqual(old.index, fresh.index)
            world.delete(old)
            self.assertFalse(world.change_type(old, 11702))
            self.assertEqual(fresh.type_id, 2790)
            world.step_npc(old, 1, 0)
            world.telejump(old, 3400, 3200)
            world.process_world_main(1)
            world.process_tick()
            self.assertIsNone(target.resolve(world))
            self.assertIs(world.get(old.index), fresh)
            self.assertEqual(world.npcs_in_range(3300, 3200, 0), [fresh])
            self.assertFalse(world._zone_index.get((425, 400, 0)))
            self.assertFalse(world.npcs_in_range(3200, 3200, 0))

    def test_return_resets_combat_and_invalidates_targets(self):
        world = self.world
        npc = self.spawn(3200)
        target = NpcTarget(npc)
        self.assertIs(target.resolve(world), npc)
        npc.retaliate_queue.append((object(), 5))
        npc.target_index = npc.aggressive_player = npc.attacking_player = 3
        npc.last_combat = npc.last_attack = npc.action_delay = 10
        npc.target_combat = npc.aggressive_combat = object()
        npc.killer_ref = object()
        world.despawn(npc, 1)
        world.process_world_main(1)
        world.process_tick()
        self.assertIs(world.get(npc.index), npc)
        self.assertIsNone(target.resolve(world))
        self.assertFalse(npc.retaliate_queue)
        self.assertIsNone(npc.target_index)
        self.assertIsNone(npc.target_combat)
        self.assertIsNone(npc.aggressive_combat)
        self.assertIsNone(npc.killer_ref)
        self.assertEqual((npc.aggressive_player, npc.attacking_player), (-1, -1))
        self.assertEqual((npc.last_combat, npc.last_attack, npc.action_delay), (0, 0, 0))

    def test_click_targets_only_a_delivered_life(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from api.npc.npc_info import NpcInfoState
        from api.player_output.interfaces import InterfaceState
        from engine.events.event_bus import EventBus
        from engine.interact.interaction_dispatcher import InteractionDispatcher
        from net.client_encoders import opnpc, opnpct
        from net.player_info import PlayerInfoState

        world = self.world
        npc = self.spawn(3200)
        state = NpcInfoState()
        player = SimpleNamespace(username="observer", cur_x=3201, cur_z=3200, cur_level=0,
                                 ui=InterfaceState(), invs={}, packet_writer=Mock(), writer=Mock(),
                                 npc_info_state=state, player_info_state=PlayerInfoState(1), interaction=None)
        dispatcher = InteractionDispatcher(None, world)
        dispatcher.bus = EventBus()
        dispatcher.bus.subscribe("npc_op1", 2790, Mock())
        cast = Mock()
        dispatcher.bus.subscribe("npc_t", 218 << 16, cast)
        views = [(3201, 3200, 0, state.render_distance)]
        state.encode_tick(3201, 3200, 0, world.prepare_updates(views))
        world.delete(npc)
        world._next_index = npc.index
        other = self.spawn(3200)
        pending = []
        state.encode_tick(3201, 3200, 0, world.prepare_updates(views), pending=pending)

        def click():
            for packet, payload in (opnpc(1, 1), opnpct(218 << 16, 0, 0, 1)):
                self.assertTrue(dispatcher.handle(player, packet[0], payload))

        click()
        self.assertIsNone(player.interaction)
        cast.assert_not_called()
        pending.pop()()
        click()
        self.assertIs(player.interaction.pathing_target, other)
        self.assertIs(cast.call_args.kwargs["npc"], other)

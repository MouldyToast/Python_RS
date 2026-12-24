import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api.config.refs import varbits, varps
from api.player_output.interfaces import InterfaceState
from content.pets.pet import PetScript, call_follower, save_pet_state
from content.pets.pet_defs import BY_ITEM_SYM
from engine.events.event_bus import EventBus
from engine.game.inv import INV_INVENTORY, get_inv
from engine.game.item import item_meta, item_stack
from engine.game.npc_world import NpcWorld
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.process.player_logout_process import PlayerLogoutProcess
from net.client_encoders import opnpct
from net.player_info import PlayerInfoState


class PetSpawnTest(unittest.TestCase):
    def setUp(self):
        self.world = NpcWorld()
        self.server = SimpleNamespace(npc_world=self.world)
        self.player = SimpleNamespace(
            username="Owner", player_index=7, cur_x=3200, cur_z=3200, cur_level=2,
            invs={}, varps=PlayerVarps(VarbitStore()),
        )
        self.pet = BY_ITEM_SYM["kqpet_walking"]
        self.inv = get_inv(self.player, INV_INVENTORY)
        self.inv[4] = (self.pet.item_id, 1)
        self.bus = EventBus()
        PetScript().startup(self.bus, self.server)
        self.enterContext(patch("api.player_output.ui_api.mes"))
        self.send = self.enterContext(patch("engine.game.inv.inv_send"))

    def drop(self):
        self.bus.publish("held_op5", self.pet.item_id, session=self.player,
                         slot=4, obj_id=self.pet.item_id, op=5)

    def follower(self):
        index = self.player.varps.get_varp(varps.follower_npc)
        npc = self.world.get(index)
        self.assertIsNotNone(npc)
        self.assertEqual(npc.face_index, self.player.player_index)
        self.assertEqual(npc.wander_radius, 0)
        self.assertEqual(npc.level, self.player.cur_level)
        return npc

    def summon_for_use(self, form, item):
        self.pet = BY_ITEM_SYM[form]
        self.inv[4] = (self.pet.item_id, 1)
        self.drop()
        self.inv[2] = (item, 1)
        self.player.ui = InterfaceState()
        self.player.player_info_state = PlayerInfoState(7)
        self.player.packet_writer = Mock()
        self.player.writer = Mock()
        self.player.interaction = None
        self.player.target_x = self.player.target_z = -1
        self.dispatcher = InteractionDispatcher(None, self.world)
        self.dispatcher.bus = self.bus
        return self.follower()

    def use(self, npc):
        (opcode, _), payload = opnpct(149 << 16, 2, self.inv[2][0], npc.index)
        self.assertTrue(self.dispatcher.handle(self.player, opcode, payload))

    def test_paid_pickpocket_roll_spawns_rocky_and_recognises_ownership(self):
        from api.stats.stats import STAT_THIEVING, init_stats
        from content.pets.pet import try_skilling_pet

        self.player.stats = init_stats()
        with patch("content.pets.pet.random.randint", return_value=1):
            self.assertTrue(try_skilling_pet(self.player, self.server, STAT_THIEVING, "man"))
            self.assertEqual(self.player._pet.form.item_id, 20663)
            original = self.follower()
            self.assertTrue(try_skilling_pet(self.player, self.server, STAT_THIEVING, "man"))
            self.assertIs(self.follower(), original)
        self.assertNotIn((20663, 1), self.inv)

    def test_resource_morph_waits_for_reach_and_keeps_the_ore(self):
        npc = self.summon_for_use("skillpetmining", 438)
        self.player.cur_x += 4
        self.use(npc)
        self.assertIs(self.follower(), npc)
        self.assertIs(self.player.interaction.pathing_target, npc)
        self.assertEqual(self.player.player_info_state.pending_face_entity, npc.index)
        self.player.cur_x = npc.cur_x + 1
        self.player.cur_z = npc.cur_z
        process_interaction(self.player, None, self.bus, 1)
        self.assertEqual(self.follower().type_id, BY_ITEM_SYM["skillpetmining_tin"].npc_id)
        self.assertEqual(self.inv[2], (438, 1))
        self.assertIsNone(self.player.interaction)

    def test_item_use_requires_ownership_and_leaves_other_components_available(self):
        npc = self.summon_for_use("skillpetmining", 438)
        other = self.world.spawn(npc.type_id, 3201, 3200, 2)
        self.use(other)
        process_interaction(self.player, None, self.bus, 1)
        self.assertIs(self.follower(), npc)
        self.assertIs(self.world.get(other.index), other)
        self.assertIsNone(self.player.interaction)
        self.assertFalse(self.bus.contains("npc_t", 149 << 16))
        self.assertFalse(self.bus.contains("npc_u", BY_ITEM_SYM["kqpet_walking"].npc_id))
        specific, generic = Mock(), Mock()
        component = 218 << 16
        self.bus.subscribe("npc_t_specific", self.bus.compose_key(npc.type_id, component), specific)
        self.bus.subscribe("npc_t", component, generic)
        (opcode, _), payload = opnpct(component, -1, -1, npc.index)
        self.dispatcher.handle(self.player, opcode, payload)
        specific.assert_called_once()
        generic.assert_not_called()
        self.assertIsNone(self.player.interaction)

    def test_morph_rejects_moved_item_and_reused_follower_slot(self):
        npc = self.summon_for_use("skillpetmining", 438)
        self.use(npc)
        self.inv[2], self.inv[3] = None, self.inv[2]
        with patch("engine.interact.interaction_processor.process_movement"):
            process_interaction(self.player, None, self.bus, 1)
            self.assertIsNone(self.player.interaction)
            self.assertIs(self.follower(), npc)
            self.inv[2], self.inv[3] = self.inv[3], None
            self.use(npc)
            self.world.delete(npc)
            self.world._next_index = npc.index
            other = self.world.spawn(npc.type_id, npc.cur_x, npc.cur_z, npc.level)
            self.assertEqual(other.index, npc.index)
            process_interaction(self.player, None, self.bus, 2)
        self.assertIsNone(self.player.interaction)
        self.assertEqual(self.player.target_x, -1)
        self.assertEqual(self.player.player_info_state.pending_face_entity, -1)
        self.assertIs(self.world.get(npc.index), other)
        self.assertEqual(self.inv[2], (438, 1))

    def test_unlock_uses_selected_stack_once_and_preserves_pending_updates(self):
        npc = self.summon_for_use("wardenpet_tumeken", 27377)
        self.player.varps.store.defs[14498] = (100, 0, 0)
        self.player.varps.set_varp(101, 7)
        self.inv[0] = (27377, 1)
        self.inv[2] = item_stack(27377, 2, {"tag": 1})
        for tick in (1, 2):
            self.use(npc)
            process_interaction(self.player, None, self.bus, tick)
            self.assertEqual(self.inv[0], (27377, 1))
            self.assertEqual(self.inv[2], (27377, 1))
            self.assertEqual(item_meta(self.inv[2]), {"tag": 1})
            self.assertEqual(self.player.varps.get_varbit(14498), 1)
            self.assertTrue({100, 101}.issubset(self.player.varps.dirty))

    def test_drop_and_morph_use_new_instance_on_same_plane(self):
        other = self.world.spawn(self.pet.npc_id, 3100, 3100, 0)
        self.drop()
        self.assertIsNone(self.inv[4])
        original = self.follower()
        self.assertIsNot(original, other)
        self.bus.publish("npc_op3", self.pet.npc_id, session=self.player, npc=original)
        morphed = self.follower()
        self.assertIsNone(self.world.get(original.index))
        self.assertEqual(morphed.type_id, BY_ITEM_SYM["kqpet_flying"].npc_id)
        self.assertEqual((morphed.cur_x, morphed.cur_z), (original.cur_x, original.cur_z))
        self.assertIs(self.world.get(other.index), other)

    def test_pickup_returns_only_the_active_form_once(self):
        self.enterContext(patch("engine.game.inv._STACKABLE", set()))
        self.drop()
        original = self.follower()
        self.bus.publish("npc_op3", self.pet.npc_id, session=self.player, npc=original)
        current = self.follower()
        for npc in (original, current, current):
            self.bus.publish("npc_op4", npc.type_id, session=self.player, npc=npc)
        self.assertEqual([item for item in self.inv if item], [(BY_ITEM_SYM["kqpet_flying"].item_id, 1)])
        self.assertFalse(self.world.npcs)
        self.assertEqual(save_pet_state(self.player), {})
        self.assertEqual(self.player.varps.get_varp(varps.follower_npc), 0)

    def test_logout_saves_follower_before_disposal(self):
        self.drop()
        follower = self.follower()
        self.player.writer = Mock(is_closing=lambda: False)
        self.player.fully_ready = True
        self.player.varps.store.defs[varbits.busy] = (1, 0, 0)
        snapshots = []

        def save(player):
            snapshots.append((save_pet_state(player), self.world.get(follower.index)))
            return True

        logout = PlayerLogoutProcess({7: self.player}, Mock(), SimpleNamespace(save=save), self.bus)
        with patch("api.instances.instance_manager.get_instance_manager", return_value=None):
            logout.shutdown()
        self.assertEqual(snapshots, [({"active_pet_item": self.pet.item}, follower)])
        self.assertIsNone(self.world.get(follower.index))

    def test_reused_slot_does_not_transfer_pet_or_grant_item(self):
        self.drop()
        original = self.follower()
        self.world.delete(original)
        self.world._next_index = original.index
        other = self.world.spawn(self.pet.npc_id, 3100, 3100, 2)
        self.assertEqual(other.index, original.index)
        self.bus.publish("npc_op4", self.pet.npc_id, session=self.player, npc=other)
        self.assertTrue(self.inv.is_empty())
        self.bus.publish("npc_op3", self.pet.npc_id, session=self.player, npc=other)
        call_follower(self.player, self.server)
        self.bus.publish_unbound("session_logout", session=self.player)
        self.assertIs(self.world.get(original.index), other)
        self.assertEqual(self.player.varps.get_varp(varps.follower_npc), 0)
        self.assertEqual(save_pet_state(self.player), {"active_pet_item": self.pet.item})

    def test_login_does_not_publish_or_dismiss_a_respawned_follower(self):
        self.player._pet_save_data = {"active_pet_item": self.pet.item}
        self.bus.publish_unbound("player_login", session=self.player)
        follower, = self.world.npcs.values()
        self.world.despawn(follower, 1)
        self.world.process_world_main(1)
        self.world.process_tick()
        self.bus.publish_unbound("player_tick", session=self.player)
        self.assertEqual(self.player.varps.get_varp(varps.follower_npc), 0)
        self.bus.publish_unbound("session_logout", session=self.player)
        self.assertIs(self.world.get(follower.index), follower)

    def test_exhausted_drop_preserves_stack_and_unrelated_same_type_npc(self):
        other = self.world.spawn(self.pet.npc_id, 3100, 3100, 0)
        other.face_index = 19
        self.inv[4] = (self.pet.item_id, 2)
        self.enterContext(patch("engine.game.npc_world.MAX_NPC_INDEX", len(self.world.npcs)))
        with self.assertLogs("rsprox.npcworld", level="WARNING"):
            self.drop()
        self.assertEqual(self.inv[4], (self.pet.item_id, 2))
        self.send.assert_not_called()
        self.assertEqual(other.face_index, 19)
        self.assertEqual(save_pet_state(self.player), {})
        self.assertEqual(self.player.varps.get_varp(varps.follower_npc), 0)

    def test_exhaustion_keeps_follower_through_call_distance_and_morph(self):
        self.drop()
        original = self.follower()
        self.enterContext(patch("engine.game.npc_world.MAX_NPC_INDEX", len(self.world.npcs)))
        self.player.cur_x += 30
        with self.assertLogs("rsprox", level="WARNING"):
            call_follower(self.player, self.server)
            self.bus.publish_unbound("player_tick", session=self.player)
            self.bus.publish("npc_op3", self.pet.npc_id, session=self.player, npc=original)
        self.assertIs(self.follower(), original)
        self.assertEqual(save_pet_state(self.player), {"active_pet_item": self.pet.item})

    def test_exhausted_login_preserves_saved_pet_for_next_login(self):
        data = {"active_pet_item": self.pet.item}
        self.player._pet_save_data = data
        self.enterContext(patch("engine.game.npc_world.MAX_NPC_INDEX", len(self.world.npcs)))
        with self.assertLogs("rsprox.npcworld", level="WARNING"):
            self.bus.publish_unbound("player_login", session=self.player)
        self.player.varps.set_varp(varps.follower_npc, 42)
        self.bus.publish_unbound("player_tick", session=self.player)
        self.assertEqual(self.player.varps.get_varp(varps.follower_npc), 0)
        self.bus.publish_unbound("session_logout", session=self.player)
        self.assertEqual(save_pet_state(self.player), data)

    def test_login_defers_slot_then_call_and_distance_replace_follower(self):
        self.player._pet_save_data = {"active_pet_item": self.pet.item}
        self.bus.publish_unbound("player_login", session=self.player)
        self.assertEqual(self.player.varps.get_varp(varps.follower_npc), 0)
        self.bus.publish_unbound("player_tick", session=self.player)
        restored = self.follower()
        self.player.cur_x += 3
        call_follower(self.player, self.server)
        called = self.follower()
        self.assertIsNone(self.world.get(restored.index))
        self.assertEqual(called.cur_x, self.player.cur_x)
        self.player.cur_x += 30
        self.bus.publish_unbound("player_tick", session=self.player)
        self.assertIsNone(self.world.get(called.index))
        self.assertEqual(self.follower().cur_x, self.player.cur_x)

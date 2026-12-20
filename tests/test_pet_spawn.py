import unittest
from types import SimpleNamespace
from unittest.mock import patch

from api.config.refs import varps
from content.pets.pet import PetScript, call_follower, save_pet_state
from content.pets.pet_defs import BY_ITEM_SYM
from engine.events.event_bus import EventBus
from engine.game.inv import INV_INVENTORY, get_inv
from engine.game.npc_world import NpcWorld
from engine.game.varbits import PlayerVarps, VarbitStore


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
        self.world.pre_tick(1)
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

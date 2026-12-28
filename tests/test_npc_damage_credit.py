from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat.combat_commons import CombatState
from api.combat.death.npc_death import process_deaths
from api.mechanics.toxins.npc_burns import NpcBurns
from api.mechanics.toxins.npc_poison import NpcToxins
from api.player.player import Player
from engine.game.npc_world import NpcWorld


class DamageCreditTests(unittest.TestCase):
    def test_lethal_pulse_cannot_transfer_credit_on_reconnect(self):
        for effect in ("burn", "poison"):
            for reconnect in (False, True):
                with self.subTest(effect=effect, reconnect=reconnect):
                    world = NpcWorld()
                    npc = world.spawn(2854, 3200, 3200, 0)
                    npc.hp = npc.max_hp = 1
                    player, replacement = Player(), Player()
                    for p in (player, replacement):
                        p.username, p.player_index, p.combat, p.logged_in = "archer", 1, CombatState(), True
                    server = SimpleNamespace(npc_world=world, bus=Mock(), npc_death_hooks=Mock())
                    defs = SimpleNamespace(death_anim=601, death_sound=2, respawn_ticks=20)
                    combat = {2854: defs}
                    if effect == "burn":
                        status = NpcBurns()
                        self.assertTrue(status.apply(player, npc, 96))
                    else:
                        status = NpcToxins()
                        self.assertTrue(status.apply(npc, player, 70, 10))
                    player.logged_in = not reconnect
                    sessions = [replacement if reconnect else player]
                    with (patch("api.combat.death.npc_death._synth_sound"),
                          patch("api.mechanics.toxins.npc_burns.get_instance_manager") as manager):
                        status.process(server, combat, {601: 1}, sessions, 100)
                        self.assertTrue(npc.dead)
                        process_deaths(server, combat, sessions, world.process_tick())
                    expected = None if reconnect else player
                    self.assertIs(server.bus.publish_unbound.call_args.kwargs["killer_session"], expected)
                    self.assertEqual(server.npc_death_hooks.on_kill.call_count, int(not reconnect))
                    if effect == "burn":
                        self.assertEqual(manager.return_value.record_damage.call_count, int(not reconnect))

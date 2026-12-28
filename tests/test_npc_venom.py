from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from api.combat.combat_commons import CombatState, PendingHit
from api.combat.death.npc_death import process_deaths
from api.combat.hit.npc_hit_processor import apply_pending_hits
from api.mechanics.toxins.npc_poison import NPC_GREEN_HITMARK, NpcToxins
from engine.game.npc_world import NpcWorld


class NpcVenomTests(unittest.TestCase):
    def setUp(self):
        self.world = NpcWorld()
        self.world.spawn(2854, 3200, 3200, 0, stationary=True)
        self.npc = self.world.get(1)
        self.npc.hp = self.npc.max_hp = 100
        self.npc.drops_loot = False
        self.defs = SimpleNamespace(death_anim=601, death_sound=2, defend_sound=3,
                                    drop_obj=-1, respawn_ticks=20)
        self.npc_combat = SimpleNamespace(get=lambda _: self.defs)
        self.durations = {601: 2}
        self.server = SimpleNamespace(npc_world=self.world, bus=Mock())
        self.player = SimpleNamespace(username="archer", logged_in=True, combat=CombatState())
        self.toxins = NpcToxins()
        roll = patch("api.mechanics.toxins.npc_poison.random.randrange", return_value=0)
        self.roll = roll.start()
        self.addCleanup(roll.stop)

    def pulse(self, tick, sessions=()):
        self.toxins.process(self.server, self.npc_combat, self.durations, sessions, tick)

    def test_last_shot_uses_its_fired_snapshot_and_venom_keeps_its_schedule(self):
        self.player.worn = [None] * 14
        self.player.combat.pending_hits.append(PendingHit(
            self.npc, 3, 1, venomous=True))
        with patch("api.combat.hit.npc_hit_processor._synth_sound"):
            apply_pending_hits(self.server, self.npc_combat, self.durations, self.player,
                               self.player.combat, 100, toxins=self.toxins)
        self.assertFalse(self.toxins.try_blowpipe_venom(self.npc, self.player, 105))
        self.pulse(129)
        self.assertEqual(self.npc.hp, 97)
        self.pulse(130)
        self.pulse(160)
        self.assertEqual(self.npc.hitsplats[-2:], [(NPC_GREEN_HITMARK, 6, 0),
                                                 (NPC_GREEN_HITMARK, 8, 0)])
        self.npc.hp = self.npc.max_hp = 200
        for tick in range(190, 371, 30):
            self.pulse(tick)
        self.assertEqual([hit[1] for hit in self.npc.hitsplats[-3:]], [18, 20, 20])

    def test_venom_immune_target_gets_poison_and_double_immunity_blocks_both(self):
        self.npc.type_id = 2042  # Zulrah: immune to both in the pinned status table.
        self.assertFalse(self.toxins.try_blowpipe_venom(self.npc, self.player, 100))
        self.npc.type_id = 3127  # TzTok-Jad: poisonable and venom-immune.
        self.assertTrue(self.toxins.try_blowpipe_venom(self.npc, self.player, 100))
        for tick in range(130, 281, 30):
            self.pulse(tick)
        self.assertEqual([entry[1] for entry in self.npc.hitsplats], [6, 6, 6, 6, 6, 5])

    def test_miss_failed_roll_and_stale_life_cannot_apply_venom(self):
        self.roll.return_value = 1
        self.assertFalse(self.toxins.try_blowpipe_venom(self.npc, self.player, 100))
        self.roll.return_value = 0
        stale = PendingHit(self.npc, 5, 1, venomous=True)
        self.npc.spawn_generation += 1
        self.player.combat.pending_hits.extend([
            stale,
            PendingHit(self.npc, 0, 1, venomous=True),
            PendingHit(self.npc, 1, 1),
        ])
        with patch("api.combat.hit.npc_hit_processor._synth_sound"):
            apply_pending_hits(self.server, self.npc_combat, self.durations, self.player,
                               self.player.combat, 100, toxins=self.toxins)
        self.pulse(130)
        self.assertEqual(self.npc.hp, 99)
        self.assertTrue(self.toxins.try_blowpipe_venom(self.npc, self.player, 140))
        self.npc.spawn_generation += 1
        self.pulse(170)
        self.assertEqual(self.npc.hp, 99)

    def test_poison_rejects_nonpositive_equal_and_weaker_severity_without_changing_owner(self):
        self.assertFalse(self.toxins.apply(self.npc, self.player, 90, 0))
        self.assertTrue(self.toxins.apply(self.npc, self.player, 100, 10))
        other = SimpleNamespace(username="other", combat=CombatState())
        for severity in (10, 9, 5):
            self.assertFalse(self.toxins.apply(self.npc, other, 120, severity))
        status = self.toxins._active[self.npc.index]
        self.assertIs(status.owner, self.player.combat.identity)
        self.assertEqual((status.severity, status.next_tick), (10, 130))

    def test_toxin_death_finishes_after_the_shooter_logs_out(self):
        self.npc.hp = 6
        self.assertTrue(self.toxins.try_blowpipe_venom(self.npc, self.player, 100))
        self.pulse(130)
        self.assertTrue(self.npc.dead)
        self.assertEqual(self.npc.hitsplats, [(NPC_GREEN_HITMARK, 6, 0)])
        for _ in range(2):
            process_deaths(self.server, self.npc_combat, (), self.world.process_tick())
        self.assertIsNone(self.world.get(self.npc.index))
        self.server.bus.publish_unbound.assert_called_once_with(
            "npc_death", npc=self.npc, killer_session=None)

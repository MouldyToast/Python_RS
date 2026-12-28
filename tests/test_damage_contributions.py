from unittest import TestCase

from api.instances.damage_contributions import DamageContributions


class ContributionTests(TestCase):
    def test_source_identity_rankings_and_clear(self):
        damage = DamageContributions()
        damage.record_player("ignored", 0)
        damage.record_npc(2, -10)
        self.assertTrue(damage.is_empty)
        damage.record_npc(7, 30)
        self.assertIsNone(damage.top_player())
        damage.record_player("Seven", 3)
        damage.record_player("7", 10)
        damage.record_player("SEVEN", 7)
        self.assertEqual(damage.size, 3)
        self.assertEqual(damage.damage_by_player("seven"), 10)
        self.assertEqual(damage.damage_by_npc(7), 30)
        self.assertEqual(damage.player_usernames(), ["seven", "7"])
        self.assertEqual(damage.top_player(), ("seven", 10))
        self.assertEqual(damage.total_damage(), 50)
        damage.record_player("7", 1)
        self.assertEqual(damage.sorted_by_damage_descending(),
                         [(("npc", 7), 30), (("player", "7"), 11), (("player", "seven"), 10)])
        damage.clear()
        self.assertEqual(damage.entries(), [])
        self.assertEqual(damage.damage_by_npc(7), 0)

    def test_phase_transfer_merges_only_players_and_caps_each_source(self):
        phase, total = DamageContributions(), DamageContributions()
        phase.record_npc(3, 45)
        phase.record_player("Owner", 12)
        phase.record_player("Guest", 5)
        total.record_player("OWNER", 2**31 - 2)
        total.record_npc(3, 2**31 + 1)
        total.absorb_from(phase)
        self.assertEqual(total.entries(), [(("player", "owner"), 2**31 - 1),
                                           (("npc", 3), 2**31 - 1), (("player", "guest"), 5)])
        self.assertEqual(phase.total_damage(), 62)
        phase.clear()
        phase.absorb_from(total)
        self.assertEqual(phase.damage_by_npc(3), 0)
        self.assertEqual(phase.size, 2)

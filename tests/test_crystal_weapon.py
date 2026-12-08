from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from content.items.bow_of_faerdhinen import BOW
from content.items.crystal_shards import CRYSTAL_SHARD
from engine.game.item import item_meta, item_stack


class CrystalWeaponTests(TestCase):
    def test_default_charges_check_and_warn(self):
        self.assertEqual(BOW.charges_of((BOW.charged, 1)), 10_000)
        self.assertEqual(BOW.charges_of((BOW.inactive, 1)), 0)
        item = BOW.with_charges((BOW.charged, 1), 501, 1999)
        session = SimpleNamespace(worn=[None, None, None, item])
        with patch("content.items.crystal_weapon._msg") as message:
            changed = BOW.use_charge(session, item)
            self.assertEqual(BOW.charges_of(changed), 500)
            message.assert_called_once_with(
                session, "<col=ff0000>Your bow of Faerdhinen has 500 charges remaining.</col>")
            session.worn[3] = changed
            BOW.check(session, wearpos=3)
            message.assert_called_with(
                session, "Your bow of Faerdhinen has 500 charges remaining, and 1% progress towards corruption.")

    def test_shard_prompt_rechecks_identity_and_caps_charges(self):
        session = object()
        bow = BOW.with_charges(item_stack(BOW.charged, 1, {"tag": True}), 19_950, 24)
        inv = [bow, (CRYSTAL_SHARD, 2), None]
        with (
            patch("content.items.crystal_weapon._get_inv", return_value=inv),
            patch("content.items.crystal_shards._get_inv", return_value=inv),
            patch("content.items.crystal_shards.count_dialog") as prompt,
            patch("content.items.crystal_weapon.inv_send"),
        ):
            BOW.add_shards(session, first_slot=0)
            _, text, submit = prompt.call_args.args
            self.assertEqual(text, "How many shards do you wish to add? (0 - 1)")
            inv[0] = BOW.with_charges(bow, 19_950, 24)
            submit(2)
            self.assertEqual(inv[1], (CRYSTAL_SHARD, 2))
            inv[0], inv[2] = None, bow
            submit(2)
            self.assertEqual(inv[1], (CRYSTAL_SHARD, 1))
            self.assertEqual(item_meta(inv[2]), {
                BOW.charges_key: {"charges": 20_000, "used": 24},
                "tag": True,
            })

    def test_one_shard_reactivates_inactive_bow(self):
        session = object()
        inv = [BOW.with_charges((BOW.inactive, 1), 0, 2000), (CRYSTAL_SHARD, 1)]
        with (
            patch("content.items.crystal_weapon._get_inv", return_value=inv),
            patch("content.items.crystal_shards._get_inv", return_value=inv),
            patch("content.items.crystal_shards.count_dialog") as prompt,
            patch("content.items.crystal_weapon.inv_send"),
        ):
            BOW.add_shards(session, first_slot=0)
            prompt.call_args.args[2](2)
        self.assertEqual(inv[0], (BOW.charged, 1))
        self.assertEqual(item_meta(inv[0])[BOW.charges_key], {"charges": 100, "used": 2000})
        self.assertIsNone(inv[1])

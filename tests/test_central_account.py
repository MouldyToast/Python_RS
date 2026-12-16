from dataclasses import replace
from datetime import datetime
from unittest import TestCase

from central_common.central.account.account_data import AccountData, CharacterData
from central_common.central.account.rights import Rights
from central_common.central.account.trusted_device_data import TrustedDeviceData
from central_common.central.account.two_factor_auth_data import TwoFactorAuthData


def account_record():
    return AccountData(
        account_id=73, account_name="sample", rights=Rights.NONE, email=None,
        character_data=CharacterData(
            character_id=985, display_name=None, previous_display_name=None,
            display_name_changed_at_millis=None, members=True, mod_level=None, world_id=None,
            coord_x=3222, coord_z=3218, coord_level=0, varps={64480: 14},
            created_at=None, last_login=None, last_logout=None, muted_until=None,
            banned_until=None, run_energy=10000, xp_rate=1.25, attrs={"demo": [1, "entry"]},
        ),
    )


class CentralAccountTests(TestCase):
    def test_rights_column_level_and_client_code_are_distinct(self):
        for raw, expected in ((None, Rights.NONE), (" ", Rights.NONE), ("unknown", Rights.NONE),
                              ("NONE, MoD,other", Rights.MOD), ("admin,MOD", Rights.ADMINISTRATOR),
                              (" mod, administrator ", Rights.ADMINISTRATOR)):
            with self.subTest(raw=raw):
                self.assertIs(Rights.from_rights_column(raw), expected)
        self.assertEqual([r.client_code for r in Rights], [0, 1, 2])
        self.assertEqual([Rights.from_level(i) for i in range(5)],
                         [Rights.NONE, Rights.NONE, Rights.MOD, Rights.ADMINISTRATOR, Rights.NONE])
        for a in Rights:
            for b in Rights:
                self.assertEqual(a.is_at_least(b), a.level >= b.level)
                self.assertEqual(a.satisfies_gate(b), a.level >= b.level)
                self.assertEqual(a.is_higher_than(b), a.level > b.level)
                self.assertEqual(a.is_lower_than(b), a.level < b.level)
        self.assertTrue(Rights.MOD.is_one_of(Rights.ADMINISTRATOR, Rights.MOD))
        self.assertFalse(Rights.NONE.is_one_of())

    def test_wire_override_leaves_stored_rights_unchanged(self):
        account = account_record()
        self.assertEqual(account.rights.wire_name(True), "ADMINISTRATOR")
        self.assertIs(account.rights.for_wire(True), Rights.ADMINISTRATOR)
        self.assertEqual(account.rights.wire_name(), "")
        self.assertFalse(account.rights.satisfies_gate(Rights.MOD))
        self.assertEqual(Rights.MOD.wire_name(), "MOD")

    def test_nullable_dates_presence_and_separate_account_character_ids(self):
        first = account_record()
        time = datetime(2026, 1, 12, 8, 30, 59, 123456)
        device = TrustedDeviceData(5, time)
        second = replace(first, trusted_devices=(device,), character_data=replace(
            first.character_data, online_central_world_id=255, online_session_heartbeat=time,
            world_id=256, character_id=986, display_name_changed_at_millis=2**42,
        ))
        self.assertEqual(first.account_id, second.account_id)
        self.assertEqual((first.character_data.character_id, second.character_data.character_id), (985, 986))
        self.assertEqual(first.trusted_devices, ())
        self.assertIsNone(first.character_data.online_central_world_id)
        self.assertIsNone(first.character_data.online_session_heartbeat)
        self.assertEqual(second.trusted_devices[0].verified_at, second.character_data.online_session_heartbeat)
        self.assertEqual(second.character_data.world_id, 256)
        self.assertEqual(second.character_data.online_central_world_id, 255)
        self.assertEqual(second.character_data.varps[64480], 14)
        self.assertEqual(second.character_data.attrs["demo"], [1, "entry"])

    def test_confirmation_needs_nonblank_secret_and_timestamp(self):
        now = datetime(2026, 1, 12)
        self.assertFalse(account_record().two_factor_auth.two_factor_confirmed)
        for secret in (None, "", " \t", "sample"):
            for timestamp in (None, now):
                data = TwoFactorAuthData(secret, "codes", timestamp)
                self.assertEqual(data.two_factor_confirmed, secret == "sample" and timestamp is not None)
                self.assertNotIn("sample", repr(data))
                self.assertNotIn("codes", repr(data))

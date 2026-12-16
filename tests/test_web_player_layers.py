import struct
import unittest

from net.player_info import PlayerInfoState


class PlayerRenderLayerTests(unittest.TestCase):
    def test_weapon_stances_reach_native_and_browser_appearance(self):
        from types import SimpleNamespace
        from net.browser_server import browser_player_position

        info = PlayerInfoState(1, "StanceTest")
        session = SimpleNamespace(player_info_state=info, cur_x=0, cur_z=0, cur_level=0)
        cases = {
            34681: (15110, 823, 15111, 820, 821, 821, 15112),  # Ascension crossbows
            34715: (15118, 15119, 15119, 15120, 15119, 15119, 15121),  # Obligator
            34717: (15118, 15119, 15119, 15120, 15119, 15119, 15121),  # uncharged
            27021: (9460, 9461, 9461, 9461, 9461, 9461, 9459),       # Colossal blade
            27610: (9857, 9863, 9859, 9859, 9861, 9862, 9860),       # Venator bow
            28338: (10169, 10170, 10170, 10170, 10170, 10170, 11170), # Soulreaper axe
            3695: (808, 823, 819, 820, 821, 821, 824),                # pet rock
            10010: (808, 823, 819, 820, 821, 821, 824),  # Insect net
            11259: (808, 823, 819, 820, 821, 821, 824),  # Magic insect net
            None: (808, 823, 819, 820, 821, 822, 824),         # unequipped
        }
        for weapon, expected in cases.items():
            with self.subTest(weapon=weapon):
                info.worn_objs[3] = weapon
                appearance = info._build_appearance()
                offset = appearance.index(b"StanceTest\x00") - 14
                self.assertEqual(struct.unpack_from(">7H", appearance, offset), expected)
                self.assertEqual(browser_player_position(session, 0)["anim"], list(expected))

        info.worn_objs[3] = 34681
        info.set_bas_override({0: 4193, 2: 4194})
        self.assertEqual(browser_player_position(session, 0)["anim"],
                         [4193, 823, 4194, 820, 821, 821, 15112])

    def test_sequence_restricted_weapons_use_female_cache_sequences(self):
        from types import SimpleNamespace
        from net.browser_server import browser_player_position

        info = PlayerInfoState(1, "StanceTest")
        info.set_design(1, info.kits, info.colors)
        session = SimpleNamespace(player_info_state=info, cur_x=0, cur_z=0, cur_level=0)
        for variants, sequences in (
            ((34715, 34717), (15126, 15127, 15127, 15128, 15127, 15127, 15129)),
            ((34725, 34727), (15142, 15143, 15143, 15144, 15143, 15143, 15145)),
        ):
            for item_id in variants:
                with self.subTest(item_id=item_id):
                    info.worn_objs[3] = item_id
                    appearance = info._build_appearance()
                    offset = appearance.index(b"StanceTest\x00") - 14
                    self.assertEqual(struct.unpack_from(">7H", appearance, offset), sequences)
                    self.assertEqual(browser_player_position(session, 0)["anim"], list(sequences))

    def test_native_appearance_and_browser_snapshot_share_the_design(self):
        from types import SimpleNamespace
        from net.browser_server import browser_player_position

        info = PlayerInfoState(1)
        session = SimpleNamespace(player_info_state=info, cur_x=0, cur_z=0, cur_level=0)
        self.assertNotIn("design", browser_player_position(session, 0))
        kits = (45, -1, 56, 61, 67, 70, 79)
        colors = (1, 2, 3, 4, 5)
        info.needs_appearance = False
        info.set_design(1, kits, colors)
        self.assertTrue(info.needs_appearance)
        appearance = info._build_appearance()
        expected_slots = b"".join(struct.pack(">H", kits[part] + 256)
                                  if part >= 0 and kits[part] >= 0 else b"\x00"
                                  for part in info.IDENTKIT_SLOT_LIST)
        self.assertTrue(appearance.startswith(b"\x01\xff\xff" + expected_slots * 2 + bytes(colors)))
        self.assertEqual(browser_player_position(session, 0)["design"],
                         "1~45,-1,56,61,67,70,79~1,2,3,4,5")


    def test_prayer_head_icon_uses_the_native_appearance_value(self):
        from types import SimpleNamespace
        from net.browser_server import browser_player_position

        info = PlayerInfoState(1)
        session = SimpleNamespace(player_info_state=info, cur_x=0, cur_z=0, cur_level=0)
        info.overhead_icon = 0
        self.assertEqual(info._build_appearance()[2], 0)
        self.assertEqual(browser_player_position(session, 0)["headIconPrayer"], 0)
        info.overhead_icon = None
        self.assertEqual(info._build_appearance()[2], 255)
        self.assertNotIn("headIconPrayer", browser_player_position(session, 0))

"""Validate shared blowpipe and Ava's recovery configuration and live consumers."""

from engine.plugin.scripts.script_context import script_context
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from api.combat.combat_manager.ranged_ammo import check_ammo, shot_ammo, spend_quiver_shot, spend_weapon_charge
from api.combat.ranged.crystal_bow import SHOTS_META, spend_crystal_shot, stage_bonuses
from api.combat.ranged.ammo_recovery import avas_recovery
from api.combat.ranged.blowpipe import (
    BlowpipeState, DARTS, LIMIT, PIPES, REJECTED_POISONED_DARTS, SCALES, spend_shot,
)
from api.combat.ranged.ranged_data import DART_AMMUNITION, load_ranged_registrations
from api.parsers.entity_defs import _parse_config_dump
from content.items.toxic_blowpipe import ToxicBlowpipePlugin
from engine.game.item import item_meta, item_stack


class RangedSupportDefinitionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dump = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.objs = _parse_config_dump(dump)
        cls.data = load_ranged_registrations()

    def test_all_added_equipment_symbols_match_revision_243_dump(self):
        blowpipe = self.data["blowpipe"]
        recovery = self.data["ammoRecovery"]
        rows = [blowpipe["scaleItem"], *blowpipe["rejectedPoisonedDarts"], *recovery["interferingTorsos"]]
        for kind in blowpipe["kinds"]:
            for pair in kind["pairs"]:
                rows.extend((pair["empty"], pair["charged"]))
        for group in recovery["capeGroups"]:
            rows.extend(group["items"])
        for row in rows:
            with self.subTest(item=row["id"]):
                self.assertEqual(self.objs[row["id"]].sym_name, row["symbol"])
        self.assertEqual(len(blowpipe["rejectedPoisonedDarts"]), 27)
        self.assertEqual(len(recovery["interferingTorsos"]), 55)
        self.assertEqual(sum(len(group["items"]) for group in recovery["capeGroups"]), 18)

    def test_shared_dart_strength_and_pipe_variants(self):
        self.assertEqual((LIMIT, SCALES), (16383, 12934))
        self.assertEqual(list(DARTS), [806, 807, 808, 3093, 809, 810, 811, 25849, 11230])
        self.assertEqual(DARTS.keys(), DART_AMMUNITION.keys())
        self.assertEqual(DARTS[25849], (28, 1936))
        self.assertEqual(DARTS[11230], (35, 1122))
        for item, (strength, graphic) in DARTS.items():
            self.assertEqual(graphic, DART_AMMUNITION[item].projectile_id)
            row = next(row for row in self.data["ammunition"] if row["id"] == item)
            self.assertEqual(strength, row["blowpipeStrength"])
        for empty, loaded in ((12924, 12926), (28687, 28688), (30373, 30374)):
            self.assertIs(PIPES[empty], PIPES[loaded])
        self.assertTrue(PIPES[12926].venomous)
        self.assertEqual((PIPES[12926].attack_bonus, PIPES[12926].strength_bonus), (30, 20))
        self.assertFalse(PIPES[30374].uses_scales)
        self.assertFalse(PIPES[30374].venomous)
        self.assertEqual((PIPES[30374].attack_bonus, PIPES[30374].strength_bonus), (50, 10))

    def test_item_handler_registration_preserves_poisoned_dart_rejection(self):
        calls = []

        def hook(kind):
            return lambda _bus, *args: calls.append((kind, *args[:-1], args[-1].__name__))

        with (patch("content.items.toxic_blowpipe.on_op_held_u", hook("held_u")),
              patch("content.items.toxic_blowpipe.on_op_held", hook("held")),
              patch("content.items.toxic_blowpipe.on_op_worn", hook("worn"))):
            ToxicBlowpipePlugin().startup(script_context(None), None)
        self.assertEqual(len(calls), 123)
        self.assertEqual([entry[2] for entry in calls[:9]], list(DARTS))
        for dart in REJECTED_POISONED_DARTS:
            self.assertIn(("held_u", 30373, dart, "_reject_dart"), calls)
            self.assertIn(("held_u", 30374, dart, "_reject_dart"), calls)
            self.assertNotIn(("held_u", 12924, dart, "_reject_dart"), calls)
        self.assertIn(("held_u", 12924, SCALES, "_load"), calls)
        self.assertNotIn(("held_u", 30373, SCALES, "_load"), calls)

    def test_recovery_rates_and_metallic_interference(self):
        for group in self.data["ammoRecovery"]["capeGroups"]:
            for item in group["items"]:
                cape = (item["id"], 1)
                self.assertEqual(avas_recovery(cape, None), group["percent"])
                for torso in self.data["ammoRecovery"]["interferingTorsos"]:
                    self.assertEqual(avas_recovery(cape, (torso["id"], 1)), 0)
        self.assertEqual(avas_recovery((10498, 1), None), 60)
        self.assertEqual(avas_recovery((10499, 1), None), 72)
        self.assertEqual(avas_recovery((22109, 1), None), 80)
        self.assertEqual(avas_recovery(None, None), 0)
        self.assertEqual(avas_recovery((995, 1), None), 0)

    def test_blowpipe_recovery_and_scale_roll_order(self):
        worn = [None] * 14
        worn[1] = (10498, 1)
        worn[3] = BlowpipeState(1, 25849, 1).write((12924, 1))
        session = SimpleNamespace(worn=worn)
        with (patch("api.combat.ranged.blowpipe.random.randrange", side_effect=(59, 0, 60, 1)) as rng,
              patch("api.player_output.output._msg")):
            self.assertTrue(spend_shot(session, 3, worn[3]))
            self.assertEqual(BlowpipeState.read(worn[3]), BlowpipeState(1, 25849, 1))
            self.assertFalse(spend_shot(session, 3, worn[3]))
            self.assertEqual(worn[3], (12924, 1))
        self.assertEqual(rng.call_args_list, [call(100), call(3), call(100), call(3)])

        worn[1] = None
        worn[3] = BlowpipeState(0, 25849, 1).write((30373, 1))
        with (patch("api.combat.ranged.blowpipe.random.randrange") as rng,
              patch("api.player_output.output._msg")):
            self.assertFalse(spend_shot(session, 3, worn[3]))
        rng.assert_not_called()
        self.assertEqual(worn[3], (30373, 1))

    def test_crystal_bow_stages_use_the_fired_items_counter(self):
        for item, next_id in ((4214, 4215), (4223, 4212), (11749, 11750), (11758, 11748)):
            with self.subTest(item=item):
                bow = item_stack(item, 1, {SHOTS_META: 248, "owner": "test"})
                session = SimpleNamespace(worn=[None] * 14)
                session.worn[3] = bow
                session.worn[13] = (882, 1)
                with (patch("api.player_output.output._send_inv"),
                      patch("api.inv_plugin.combat_equipment_ops.after_equipment_change") as refresh,
                      patch("api.combat.combat_manager.ranged_ammo._msg")):
                    self.assertEqual(shot_ammo(item, session.worn), (3, bow, 4214))
                    spend_weapon_charge(session, 3, bow, self)
                    self.assertEqual(item_meta(session.worn[3])[SHOTS_META], 249)
                    self.assertEqual(item_meta(bow)[SHOTS_META], 248)
                    refresh.assert_not_called()
                    spend_weapon_charge(session, 3, session.worn[3], self)
                    refresh.assert_called_once_with(self, session, preserve_special=True)
                    self.assertEqual(session.worn[3], (next_id, 1))
                    self.assertEqual(item_meta(session.worn[3]), {"owner": "test"})
                    self.assertEqual(check_ammo(None, session, next_id, session.worn[3]),
                                     next_id not in (4212, 11748))
                    self.assertEqual(session.worn[13], (882, 1))
        self.assertEqual(stage_bonuses(4216), (96, 76))
        self.assertEqual(stage_bonuses(11758), (68, 62))
        for static in (23983, 24123):
            bow = (static, 1)
            self.assertIs(spend_crystal_shot(bow), bow)

    def test_ether_bows_pay_only_their_own_last_charge(self):
        for item, key in ((22550, "revenant-weapon:charges"), (27655, "webweaver-bow:charges")):
            session = SimpleNamespace(worn=[None] * 14)
            session.worn[3] = item_stack(item, 1, {key: 1, "owner": 7})
            session.worn[13] = (882, 10)
            slot, stack, flight = shot_ammo(item, session.worn)
            self.assertEqual((slot, flight), (3, item))
            self.assertTrue(check_ammo(None, session, item, stack))
            with (patch("api.player_output.output._send_inv"),
                  patch("api.combat.combat_manager.ranged_ammo._msg") as message):
                spend_weapon_charge(session, slot, stack, None)
                self.assertEqual(item_meta(session.worn[3]), {"owner": 7})
                self.assertEqual(session.worn[13], (882, 10))
                self.assertFalse(check_ammo(None, session, item, session.worn[3]))
                message.assert_called_once()

    def test_quiver_recovery_thresholds_and_deferred_drop(self):
        npc = SimpleNamespace(cur_x=3200, cur_z=3201, level=0)
        for roll, remaining, drop in ((19, 1, False), (39, 1, True), (40, 2, False)):
            with self.subTest(roll=roll):
                worn = [None] * 14
                worn[1] = (10498, 1)
                worn[13] = item_stack(11212, 2, {"test": 1})
                session = SimpleNamespace(worn=worn, username="test")
                ground = Mock()
                with (patch("api.combat.combat_manager.ranged_ammo.random.randrange", return_value=roll),
                      patch("api.combat.combat_manager.ranged_ammo.get_ground_objs", return_value=ground),
                      patch("api.player_output.output._send_inv") as send):
                    spend_quiver_shot(session, npc, 13, 105)
                self.assertEqual(worn[13], item_stack(11212, remaining, {"test": 1}))
                self.assertEqual(send.call_count, int(remaining != 2))
                if drop:
                    ground.schedule_drop.assert_called_once_with(
                        105, "test", 11212, 3200, 3201, 0, {"test": 1}, count=1)
                else:
                    ground.schedule_drop.assert_not_called()
                ground.spawn_and_send.assert_not_called()

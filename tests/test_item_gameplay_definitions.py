"""Regression coverage for the shared revision-243 item gameplay catalogue."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from api.combat.combat_commons.bas_anim_data import DEFAULT_BAS, _tsps_weapon_stances, resolve_bas
from api.combat.combat_commons.defend_anim_data import resolve_defend_anim
from api.combat.combat_weapon.combat_equipment import EquipmentDefs, UNARMED_SOUNDS
from api.combat.combat_weapon.weapon_attack_animations import block_animation
from api.parsers.entity_defs import _parse_config_dump
from api.parsers.item_gameplay_definitions import load_legacy_item_gameplay
from tools.import_tsps_weapon_stances import check_animation_coverage


class LegacyItemGameplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "data/osrs-dumps/config/dump.obj"
        cls.objs = _parse_config_dump(path)
        cls.equipment = EquipmentDefs(SimpleNamespace(objs=cls.objs))
        cls.catalogue = load_legacy_item_gameplay()

    def test_all_records_resolve_to_revision_243_symbols(self):
        for item_id, item in self.catalogue.by_id.items():
            with self.subTest(item_id=item_id):
                self.assertEqual(item.symbol, self.objs[item_id].sym_name)
                self.assertIs(item, self.catalogue.by_symbol[item.symbol])

    def test_legacy_records_only_keep_uncovered_animation_fields(self):
        rows = self.catalogue.by_id
        self.assertEqual(len(rows), 1108)
        self.assertEqual(sum(r.weapon_fx is not None for r in rows.values()), 984)
        self.assertEqual(sum(r.ammo_fx is not None for r in rows.values()), 175)
        stances, _ = _tsps_weapon_stances()
        bas_ids = {i for i, row in rows.items() if row.base_animations is not None}
        block_ids = {i for i, row in rows.items() if row.block_anim is not None}
        self.assertEqual(bas_ids, {10010, 11259, 25987, 25989})
        self.assertEqual(len(block_ids), 30)
        self.assertFalse(bas_ids.intersection(stances))
        for i in block_ids:
            self.assertIsNone(block_animation(i), i)
            self.assertEqual(resolve_defend_anim(i, None), rows[i].block_anim)
        for i, row in rows.items():
            self.assertTrue(row.weapon_fx or row.ammo_fx or i in bas_ids or i in block_ids, i)
        # Bronze scimitar: raw weapon FX and defend resolver have distinct values.
        self.assertEqual(rows[1321].weapon_fx.block_anim, -1)
        self.assertIsNone(rows[1321].block_anim)
        self.assertEqual(resolve_defend_anim(1321, None), 388)

    def test_import_rejects_lost_ids_even_if_total_count_is_unchanged(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "animations.json"
            path.write_text('{"blocks":{"35":424,"1321":388}}', encoding="utf-8")
            check_animation_coverage(path, blocks={35: 424, 1321: 388})
            with self.assertRaisesRegex(ValueError, "blocks.*1321"):
                check_animation_coverage(path, blocks={35: 424, 4151: 1659})

    def test_net_and_heka_equipment_slots_and_historical_stances(self):
        for item_id in (10010, 11259):
            self.assertEqual(self.equipment.wearpos(item_id)[0], 3)
        for item_id in (25987, 25989):
            self.assertEqual(self.objs[item_id].name, "Null")
            self.assertIsNone(self.equipment.wearpos(item_id)[0])
            self.assertEqual(resolve_bas(item_id), (813, 1209, 1205, 1206, 1207, 1208, 1210))
            self.assertEqual(resolve_defend_anim(item_id, None), 415)

    def test_missing_tsps_weapon_keeps_legacy_values(self):
        # Hunter butterfly net: no TSPS item attack/appearance profile.
        fx = self.equipment.weapon_fx(10010)
        self.assertEqual(fx.anims, (428, 440, 429, 428))
        self.assertEqual(fx.sounds, UNARMED_SOUNDS)
        self.assertEqual(fx.category, "Spear")
        self.assertEqual(self.equipment.weapon_attack_animation(
            10010, 1, "slash", against_npc=True), 440)
        self.assertEqual(resolve_bas(10010), (813, 1209, 1205, 1206, 1207, 1208, 1210))
        self.assertEqual(resolve_bas(11259, 1), (6604, 6611, 6607, 6608, 6610, 6609, 6603))

    def test_defend_fallback_and_offhand_priority(self):
        # Broken Iban staff: legacy block only; offhand still wins.
        self.assertEqual(resolve_defend_anim(1410, None), 420)
        self.assertEqual(resolve_defend_anim(1410, 4151), 1659)
        self.assertEqual(resolve_defend_anim(995, None), 424)
        self.assertIsNone(self.catalogue.block_anim(35))
        self.assertEqual(resolve_defend_anim(1410, 35), 424)
        self.assertEqual(resolve_defend_anim(4151, 27550), 1156)
        self.assertEqual(resolve_defend_anim(35, None), 424)

    def test_ammunition_fallback_and_tsps_priority(self):
        # Bronze thrownaxe and adamant javelin retain legacy projectile FX.
        self.assertEqual(self.equipment.ammo_fx(800), (36, 43))
        self.assertEqual(self.equipment.ammo_fx(829), (204, None))
        self.assertEqual(self.equipment.ammo_fx(995), (None, None))
        self.assertEqual(self.catalogue.by_id[21905].ammo_fx, (1468, -1))
        self.assertEqual(self.equipment.ammo_fx(21905), (27, None))

    def test_tsps_appearance_still_precedes_legacy_and_defaults(self):
        self.assertIsNone(self.catalogue.base_animations(4151))
        self.assertEqual(resolve_bas(4151), (808, 823, 1660, 820, 821, 821, 1661))
        self.assertEqual(resolve_bas(34681), (15110, 823, 15111, 820, 821, 821, 15112))
        self.assertEqual(resolve_bas(None), DEFAULT_BAS)
        self.assertEqual(resolve_bas(995), DEFAULT_BAS)

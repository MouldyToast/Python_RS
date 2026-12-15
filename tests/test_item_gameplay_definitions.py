"""Regression coverage for the shared revision-243 item gameplay catalogue."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from api.combat.combat_commons.bas_anim_data import DEFAULT_BAS, resolve_bas
from api.combat.combat_commons.defend_anim_data import resolve_defend_anim
from api.combat.combat_weapon.combat_equipment import EquipmentDefs, UNARMED_SOUNDS, WEAPON_CATEGORY_IDS
from api.combat.combat_weapon.weapon_attack_animations import weapon_category
from api.combat.combat_scripts.combat_nvp import _player_block_anim
from api.parsers.entity_defs import _parse_config_dump
from api.parsers.item_gameplay_definitions import LEGACY_ITEM_GAMEPLAY_PATH, load_legacy_item_gameplay
from net.player_info import PlayerInfoState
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

    def test_legacy_records_only_keep_weapon_fx(self):
        rows = self.catalogue.by_id
        self.assertEqual(len(rows), 984)
        self.assertEqual(sum(r.weapon_fx is not None for r in rows.values()), 984)
        data = json.loads(LEGACY_ITEM_GAMEPLAY_PATH.read_text(encoding="utf-8"))
        for row in data["items"]:
            self.assertEqual(row.keys(), {"id", "symbol", "weaponFx"}, row["id"])
            self.assertNotIn("blockAnim", row["weaponFx"])
            self.assertNotIn("projectileType", row["weaponFx"])
        self.assertEqual(resolve_defend_anim(1321, None), 388)

    def test_imported_categories_and_remaining_fallbacks(self):
        for item_id, row in self.catalogue.by_id.items():
            fx = self.equipment.weapon_fx(item_id)
            if weapon_category(item_id) is not None:
                self.assertIsNone(row.weapon_fx.category, item_id)
                self.assertEqual(WEAPON_CATEGORY_IDS[fx.category], weapon_category(item_id), item_id)
            if row.weapon_fx.speed:
                self.assertLessEqual(self.equipment.param(item_id, 14), 0, item_id)
                self.assertEqual(fx.speed, row.weapon_fx.speed, item_id)
            self.assertGreaterEqual(fx.attack_range, 1, item_id)

    def test_category_source_does_not_set_attack_speed(self):
        for item_id, speed in ((9044, 6), (20553, 5), (21006, 4), (13080, 7), (4214, 5)):
            self.assertEqual(self.equipment.weapon_fx(item_id).speed, speed, item_id)

    def test_import_rejects_lost_ids_even_if_total_count_is_unchanged(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "animations.json"
            path.write_text('{"blocks":{"35":424,"1321":388}}', encoding="utf-8")
            check_animation_coverage(path, blocks={35: 424, 1321: 388})
            with self.assertRaisesRegex(ValueError, "blocks.*1321"):
                check_animation_coverage(path, blocks={35: 424, 4151: 1659})

    def test_net_and_heka_appearance_uses_tsps_defaults(self):
        state = PlayerInfoState(1)
        for item_id in (10010, 11259, 25987, 25989):
            if item_id in (25987, 25989):
                self.assertEqual(self.objs[item_id].name, "Null")
                self.assertIsNone(self.equipment.wearpos(item_id)[0])
            else:
                self.assertEqual(self.equipment.wearpos(item_id)[0], 3)
            state.worn_objs[3] = item_id
            for gender in (0, 1):
                state.gender = gender
                expected = DEFAULT_BAS if item_id in (25987, 25989) else (808, 823, 819, 820, 821, 821, 824)
                self.assertEqual(state.render_animations(), expected)

    def test_insect_net_uses_imported_spear_style(self):
        fx = self.equipment.weapon_fx(10010)
        self.assertEqual(fx.anims, (428, 440, 429, 428))
        self.assertEqual(fx.sounds, UNARMED_SOUNDS)
        self.assertEqual(fx.category, "Spear")
        self.assertEqual(self.equipment.weapon_attack_animation(
            10010, 1, "slash", against_npc=True), 2081)

    def test_retired_blocks_use_item_definition_default(self):
        for item_id in (
            1410, 9898, 10010, 10826, 10888, 11259, 16890, 16891, 20473, 20483,
            21865, 24619, 25625, 25633, 25987, 25989, 27550, 27551, 27553, 27902,
            27906, 27910, 27922, 28238, 28240, 28242, 28244, 28807, 29433, 29435,
        ):
            with self.subTest(item_id=item_id):
                self.assertEqual(resolve_defend_anim(item_id, None), 424)
                self.assertEqual(resolve_defend_anim(4151, item_id), 424)

    def test_player_selects_positive_shield_before_looking_up_block(self):
        session = SimpleNamespace(worn=[None] * 14)
        session.worn[3] = (4151, 1)
        for shield, expected in (
            (None, 1659), (-1, 1659), (0, 1659), (12954, 4177),
            (27550, 424), (10826, 424), (max(self.objs) + 1, 424),
        ):
            session.worn[5] = None if shield is None else (shield, 1)
            self.assertEqual(_player_block_anim(self.equipment, session), expected, shield)

    def test_registered_ammunition_and_unknown_items(self):
        # Bronze thrownaxe and adamant javelin resolve through RangedData.
        self.assertEqual(self.equipment.ammo_fx(800), (36, 43))
        self.assertEqual(self.equipment.ammo_fx(829), (204, None))
        self.assertEqual(self.equipment.ammo_fx(995), (None, None))
        self.assertNotIn(21905, self.catalogue.by_id)
        self.assertEqual(self.equipment.ammo_fx(21905), (27, None))

    def test_tsps_appearance_and_defaults(self):
        self.assertEqual(resolve_bas(4151), (808, 823, 1660, 820, 821, 821, 1661))
        self.assertEqual(resolve_bas(34681), (15110, 823, 15111, 820, 821, 821, 15112))
        self.assertEqual(resolve_bas(None), DEFAULT_BAS)
        self.assertEqual(resolve_bas(995), DEFAULT_BAS)

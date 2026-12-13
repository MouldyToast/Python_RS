"""Regression coverage for the read-only cache revision audit."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.cache_diff import Reference, Snapshot, callers, compare, declarations


class CacheDiffTests(unittest.TestCase):
    def dump(self, root, *, weapon="84:52", end=3, capacity=2, arguments="int $value"):
        files = {
            "symbols/interface.sym": "84\tequipment\n",
            "symbols/toplevelinterface.sym": "",
            "symbols/overlayinterface.sym": "",
            "symbols/varc.sym": "",
            "symbols/component.sym": f"{weapon}\tequipment:tooltip\n84:54\tequipment:unassigned\n",
            "symbols/varp.sym": "20\tparent\n",
            "symbols/varbit.sym": "8\toption\n9\tremoved\n",
            "symbols/clientscript.sym": "9\t[clientscript,init]\n",
            "symbols/inv.sym": "518\ttradingpost_sell_0\n",
            "config/dump.varbit": f"// 8\n[option]\nbasevar=parent\nstartbit=1\nendbit={end}\n",
            "config/dump.inv": f"// 518\n[tradingpost_sell_0]\nsize={capacity}\n",
            "interface/equipment.if3": f"// {weapon}\n[tooltip]\ntype=layer\nonload=init\n",
            "script/[clientscript,init].cs2": f"// 9\n[clientscript,init]({arguments})\n",
        }
        for name, body in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding="utf-8")

    def test_identical_and_changed_definitions(self):
        with TemporaryDirectory() as directory:
            old_path, new_path = Path(directory) / "old", Path(directory) / "new"
            self.dump(old_path)
            self.dump(new_path, weapon="84:51", end=4, capacity=3, arguments="string $value")
            old, new = Snapshot(old_path), Snapshot(new_path)
            refs = [
                Reference("component", "equipment:tooltip", (84, 52), "refs:1", "components.tooltip"),
                Reference("varbit", "option", 8, "refs:2", "varbits.option"),
                Reference("clientscript", "init", 9, "refs:3", "client_scripts.init"),
                Reference("inv", "tradingpost_sell_0", 518, "inv:1", "INV_SIZES", 2),
            ]
            uses = {"varbits.option": ["content/consumer.py:5"]}
            self.assertEqual(compare(old, old, refs, uses)["summary"], {"matches target": 4})
            report = compare(old, new, refs, uses)
        component, varbit, script, inventory = report["rows"]
        self.assertEqual(component["action"], "update declaration")
        self.assertEqual(component["target_id"], (84, 51))
        self.assertEqual(varbit["action"], "review definition")
        self.assertEqual(varbit["old_id"], varbit["target_id"])
        self.assertEqual(varbit["target_definition"], {"parent_varp": 20, "start_bit": 1, "end_bit": 4})
        self.assertEqual(varbit["callers"], ["content/consumer.py:5"])
        self.assertEqual(script["target_definition"], {"parameter_types": ["string"]})
        self.assertEqual(inventory["action"], "review capacity")
        self.assertEqual(inventory["target_definition"], {"capacity": 3})

    def test_missing_and_unassigned_stay_distinct(self):
        with TemporaryDirectory() as directory:
            old_path, new_path = Path(directory) / "old", Path(directory) / "new"
            self.dump(old_path)
            self.dump(new_path)
            (new_path / "symbols/varbit.sym").write_text("8\toption\n", encoding="utf-8")
            (new_path / "symbols/component.sym").write_text(
                "84:52\tequipment:tooltip\n84:-1\tequipment:unassigned\n", encoding="utf-8",
            )
            refs = [
                Reference("varbit", "removed", 9, "refs:1", "varbits.removed"),
                Reference("component", "equipment:unassigned", (84, 54), "refs:2", "components.unassigned"),
            ]
            report = compare(Snapshot(old_path), Snapshot(new_path), refs, {})
        self.assertEqual(report["summary"], {"missing": 1, "unassigned": 1})

    def test_static_inventory_name_and_alias_callers(self):
        refs = """
_INTERFACE_ALIASES = {"worn": "equipment"}
class interfaces:
    worn = 84
class components:
    tooltip = Comp(interfaces.worn, 52, "equipment:tooltip")
FRAME_TARGETS = {interfaces.worn: {"tooltip": 52}}
_FRAME_IFACE_NAMES = {interfaces.worn: "equipment"}
"""
        inv = "INV_COLLECTION = 518\nINV_SIZES = {INV_COLLECTION: 2}\n"
        declared = declarations(refs, inv, "518\ttradingpost_sell_0\n")
        self.assertEqual([entry.name for entry in declared],
                         ["equipment", "equipment:tooltip", "equipment:tooltip", "tradingpost_sell_0"])

        class SourceTree:
            commit = "test"

            def run(self, *args):
                return "test:content/consumer.py\n"

            def read(self, path):
                return ("from api.config import refs as settings\n"
                        "from api.config.refs import components as widgets\n"
                        "from engine.game.inv import INV_SIZES\n"
                        "a = settings.components.tooltip\n"
                        "b = widgets.tooltip\n"
                        "c = INV_SIZES[518]\n")

        self.assertEqual(callers(SourceTree()), {
            "components.tooltip": ["content/consumer.py:4", "content/consumer.py:5"],
            "INV_SIZES": ["content/consumer.py:6"],
        })


if __name__ == "__main__":
    unittest.main()

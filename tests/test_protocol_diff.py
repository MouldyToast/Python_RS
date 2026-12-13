"""Offline regression fixtures for the revision audit."""

import os
from pathlib import Path
import unittest

from net import interface_codecs, protocol, state_codecs
from net.messages import MoveGameClick
from tools.protocol_diff import (
    GitTree, catalogue_status, codec_probes, collisions, compare, markdown,
    python_catalogue, rsprox_catalogue, rsprox_root,
)


class FixtureTree:
    def __init__(self, commit, files):
        self.commit = commit
        self.files = files

    def read(self, path):
        return self.files[path]

    def paths(self, path=""):
        return {name for name in self.files if name.startswith(path)}


def rsprox_fixture(revision):
    files = {}
    for flow, namespace, entries in (
        ("incoming", "Client", {"MOVE_GAMECLICK": (114 if revision == 239 else 47, "Prot.VAR_BYTE")}),
        ("outgoing", "Server", {
            "IF_OPENSUB": (7 if revision == 239 else 1, 7),
            "IF_SETEVENTS_V2": (108 if revision == 239 else 46, 16),
            "VARP_LARGE": (12 if revision == 239 else 90, 6),
            ("NPC_INFO_SMALL_V5" if revision == 239 else "NPC_INFO_SMALL_V6"): (85 if revision == 239 else 147, "Prot.VAR_SHORT"),
        }),
    ):
        root = rsprox_root(revision, flow)
        stem = f"{root}/prot/Game{namespace}Prot"
        files[stem + "Id.kt"] = "\n".join(f"const val {name} = {op}" for name, (op, _) in entries.items())
        files[stem + ".kt"] = "\n".join(
            f"    {name}(Game{namespace}ProtId.{name}, {size})," for name, (_, size) in entries.items()
        )
        for (direction, _), probes in codec_probes():
            if (flow == "incoming") != (direction == "client_to_server"):
                continue
            probe = probes[revision == 243]
            files[f"{root}/codec/{probe.decoder}"] = "\n".join(
                f"val {field} = buffer.{method}()"
                for field, method in (item.split(":") for item in probe.reads)
            )
    return FixtureTree(f"rsprox-{revision}", files), revision


PYTHON_CATALOGUE = "net/protocol_defs.py"
OLD_INTERFACE = """def build_if_open_sub(interface_id, combined, sub_type):
    buf.p2_alt3(interface_id)
    buf.p4_alt3(combined)
    buf.p1(sub_type)
"""
NEW_INTERFACE = """def open_sub(interface_id, dest_interface, dest_component, sub_type):
    buf.p2(interface_id)
    buf.pdata(pack_combined(dest_interface, dest_component).to_bytes(4, "big"))
    buf.p1_alt3(sub_type)
"""


class ProtocolDiffTests(unittest.TestCase):
    def test_catalogues_parse_multiline_and_report_unresolved(self):
        upstream, issues = rsprox_catalogue(
            """    MOVE_GAMECLICK(
                GameClientProtId.MOVE_GAMECLICK,
                Prot.VAR_BYTE,
            ),
            UNKNOWN(GameClientProtId.MISSING_ID, 2),
            RECONNECT(0xFF, Prot.VAR_SHORT);
            """,
            "const val MOVE_GAMECLICK = 47", "GameClientProt.kt",
        )
        self.assertEqual(upstream["MOVE_GAMECLICK"].length, "VAR_BYTE")
        self.assertEqual(upstream["RECONNECT"].opcode, 255)
        self.assertIn("unresolved declaration UNKNOWN", issues[0])
        packets, issues = python_catalogue(
            "class ServerProt:\n    X = ServerPacket(1, 7)\n    Y = (1, 3)\n    Z = unknown()\n"
            "    ZONE_A = (-1, 4)\n    ZONE_B = (-1, 4)\n",
            "ServerProt", PYTHON_CATALOGUE,
        )
        self.assertEqual(list(collisions(packets)), ["opcode 1 has ambiguous names X, Y"])
        self.assertIn("unresolved declaration Z", issues[0])
        self.assertEqual(catalogue_status(None, packets["X"], None), "missing")

    def compare_interface(self, opcode, codec_path, source, aliases=None):
        python = FixtureTree("python", {
            PYTHON_CATALOGUE: f"class ClientProt:\n    MOVE_GAMECLICK = (47, VAR_BYTE)\n"
                              f"class ServerProt:\n    IF_OPENSUB = ServerPacket({opcode}, 7)\n",
            codec_path: source,
        })
        report = compare(rsprox_fixture(239), rsprox_fixture(243), python, PYTHON_CATALOGUE, aliases=aliases)
        return report, {row["name"]: row for row in report["rows"]}

    def test_old_target_and_equal_size_stale_codec(self):
        old = "api/player_output/interfaces.py"
        new = "net/interface_codecs.py"
        for opcode, path, source, catalogue, codec, action in (
            (7, old, OLD_INTERFACE, "matches old", "matches old", "port or review catalogue"),
            (1, new, NEW_INTERFACE, "matches target", "matches target", "reviewed layout matches"),
            (1, old, OLD_INTERFACE, "matches target", "matches old", "port codec"),
            (1, new, NEW_INTERFACE.replace("p1_alt3", "p1"), "matches target", "manual review", "review codec"),
        ):
            with self.subTest(action=action):
                report, rows = self.compare_interface(opcode, path, source)
                row = rows["IF_OPENSUB"]
                self.assertEqual((row["catalogue"], row["codec"]["status"], row["action"]), (catalogue, codec, action))
                self.assertEqual(row["change"], "opcode, read layout")
                self.assertEqual(rows["IF_SETEVENTS_V2"]["catalogue"], "missing")
                self.assertEqual(rows["NPC_INFO_SMALL_V5"]["change"], "removed or renamed")
                self.assertIn("IF_OPENSUB", markdown(report))

    def test_explicit_replacement(self):
        _, rows = self.compare_interface(1, "net/interface_codecs.py", NEW_INTERFACE, {
            ("server_to_client", "NPC_INFO_SMALL_V5"): "NPC_INFO_SMALL_V6",
        })
        self.assertNotIn("NPC_INFO_SMALL_V5", rows)
        self.assertEqual(rows["NPC_INFO_SMALL_V6"]["old"]["opcode"], 85)
        self.assertEqual(rows["NPC_INFO_SMALL_V6"]["change"], "name, opcode")

    def test_reviewed_revision_243_wire_vectors(self):
        self.assertEqual(protocol.decode_movement(MoveGameClick, bytes.fromhex("12 ab 85 23 81")),
                         MoveGameClick(0x12AB, 0x2305, 1))
        self.assertEqual(interface_codecs.open_sub(0x12AB, 161, 16, 0),
                         bytes.fromhex("12 ab 00 a1 00 10 80"))
        self.assertEqual(interface_codecs.set_events(0x2345, 0x189, 0x183, 0x456, 0x09ABCDEF12345678),
                         bytes.fromhex("56 78 12 34 01 03 89 01 45 23 56 04 ef cd ab 09"))
        _, varp, _ = state_codecs.encode_varp(0x1234, 0x12345678, "fixture")
        self.assertEqual(varp, bytes.fromhex("34 12 78 56 12 b4"))


if os.environ.get("PYTHON_RS_RSPROX_CHECKOUT"):
    class PinnedProtocolDiffTests(unittest.TestCase):
        def test_actual_239_to_243_sources(self):
            pin = "ff7f31d0ab2bb50f6d17955cbf714ef71923eafa"
            rsprox = GitTree.resolve(Path(os.environ["PYTHON_RS_RSPROX_CHECKOUT"]), pin)
            cases = {
                "MOVE_GAMECLICK": (114, 47, "VAR_BYTE"),
                "MOVE_MINIMAPCLICK": (67, 100, "VAR_BYTE"),
                "IF_OPENSUB": (7, 1, 7),
                "IF_SETEVENTS_V2": (108, 46, 16),
                "VARP_LARGE": (12, 90, 6),
            }
            reports = {}
            for rev, status, ref in (
                (239, "matches old", "f6e9696b33bddc6a264f03b75ad388309abc9c6e"),
                (243, "matches target", "dd50802067b285bfec8a12da4ea2d00a4ae06300"),
            ):
                python = GitTree.resolve(Path(__file__).resolve().parents[1], ref)
                report = compare((rsprox, 239), (rsprox, 243), python, f"net/protocol_defs_r{rev}.py")
                self.assertEqual(report["issues"], [])
                rows = {row["name"]: row for row in report["rows"]}
                reports[rev] = report
                for name, (old_id, target_id, size) in cases.items():
                    with self.subTest(rev=rev, name=name):
                        row = rows[name]
                        self.assertEqual((row["old"]["opcode"], row["target"]["opcode"]), (old_id, target_id))
                        self.assertEqual((row["old"]["length"], row["target"]["length"]), (size, size))
                        self.assertIn("read layout", row["change"])
                        self.assertEqual(row["catalogue"], status)
                        self.assertEqual(row["codec"]["status"], status)
            expected_counts = {"client_to_server": (101, 110, 92, 92, 0),
                               "server_to_client": (149, 164, 127, 124, 0)}
            for direction, expected in expected_counts.items():
                old, target = [
                    {row["name"]: row["python"] for row in reports[rev]["rows"]
                     if row["direction"] == direction and row["python"]}
                    for rev in (239, 243)
                ]
                shared = old.keys() & target.keys()
                self.assertEqual((len(old), len(target), len(shared),
                                  sum(old[name]["opcode"] != target[name]["opcode"] for name in shared),
                                  sum(old[name]["length"] != target[name]["length"] for name in shared)), expected)


if __name__ == "__main__":
    unittest.main()

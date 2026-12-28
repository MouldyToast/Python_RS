"""Read-only desktop protocol comparison for pinned rsprox and Python_RS trees."""

import argparse
import ast
from collections import Counter
from dataclasses import asdict, dataclass
from itertools import groupby
import json
from pathlib import Path
import re
import subprocess


DIRECTIONS = {
    "client_to_server": ("incoming", "Client"),
    "server_to_client": ("outgoing", "Server"),
}


@dataclass(frozen=True)
class Packet:
    opcode: int
    length: int | str
    source: str


@dataclass(frozen=True)
class GitTree:
    repo: Path
    commit: str

    @classmethod
    def resolve(cls, repo, ref):
        result = subprocess.check_output(
            ["git", "-C", repo, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}"],
            text=True,
        )
        return cls(repo, result.strip())

    def run(self, *args):
        return subprocess.check_output(["git", "-C", self.repo, *args], text=True)

    def read(self, path):
        return self.run("show", f"{self.commit}:{path}")

    def paths(self, directory=""):
        return set(self.run("ls-tree", "-r", "--name-only", self.commit, "--", directory or ".").splitlines())


def literal(text):
    text = text.strip()
    if text.removeprefix("Prot.") in {"VAR_BYTE", "VAR_SHORT"}:
        return text.removeprefix("Prot.")
    return int(text, 0)


def rsprox_catalogue(source, ids, path):
    constants = {
        name: literal(value)
        for name, value in re.findall(r"const val (\w+)\s*=\s*(0[xX][0-9a-fA-F]+|\d+)\s*$", ids, re.M)
    }
    packets, issues = {}, []
    entries = re.finditer(r"^[ \t]*([A-Z][A-Z_0-9]+)[ \t]*\(", source, re.M)
    for declaration in entries:
        name = declaration[1]
        line_no = source.count("\n", 0, declaration.start()) + 1
        source_ref = f"{path}:{line_no}"
        try:
            opcode, size = re.match(r"\s*([^,\n]+),\s*([^,\n)]+)\s*,?\s*\)", source[declaration.end():]).groups()
            opcode = opcode.strip()
            if "." in opcode:
                opcode = constants[opcode.rsplit(".", 1)[1]]
            else:
                opcode = literal(opcode)
            insert(packets, issues, name, Packet(opcode, literal(size), source_ref))
        except (AttributeError, KeyError, ValueError):
            issues.append(f"{source_ref} unresolved declaration {name}")
    return packets, issues


def python_catalogue(source, namespace, path):
    packets, issues = {}, []
    cls = next(node for node in ast.parse(source).body
               if isinstance(node, ast.ClassDef) and node.name == namespace)
    for node in cls.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name) or not target.id.isupper():
            continue
        name = target.id
        source_ref = f"{path}:{node.lineno}"
        try:
            value = node.value
            if isinstance(value, ast.Tuple):
                opcode, size = value.elts
            elif isinstance(value, ast.Call) and ast.unparse(value.func) == "ServerPacket" and not value.keywords:
                opcode, size = value.args
            else:
                raise ValueError
            insert(packets, issues, name, Packet(literal(ast.unparse(opcode)),
                                                literal(ast.unparse(size)), source_ref))
        except ValueError:
            issues.append(f"{source_ref} unresolved declaration {name}")
    return packets, issues


def insert(packets, issues, name, packet):
    if name in packets:
        issues.append(f"{packet.source} duplicate declaration {name}")
    packets[name] = packet


def collisions(packets):
    by_opcode = sorted((packet.opcode, name) for name, packet in packets.items())
    for opcode, entries in groupby(by_opcode, key=lambda item: item[0]):
        names = [name for _, name in entries]
        if opcode >= 0 and len(names) > 1:
            yield f"opcode {opcode} has ambiguous names {', '.join(names)}"


@dataclass(frozen=True)
class PythonProbe:
    path: str
    function: str
    statements: tuple[str, ...]


@dataclass(frozen=True)
class CodecProbe:
    decoder: str
    reads: tuple[str, ...]
    python: PythonProbe


# These probes check reviewed field-order statements. Other codecs, or a
# refactored implementation that no longer fits a probe, require review.
OLD_MOVEMENT = PythonProbe("engine/process/player_input_process.py", "_handle_client_packet", (
    "dest_x = payload[0] | (payload[1] << 8)",
    "dest_z = payload[2] | (payload[3] << 8)",
    "key_combo = (128 - payload[4]) & 0xff",
))
NEW_MOVEMENT = PythonProbe("net/protocol.py", "decode_movement", (
    "return message_type(buf.g2(), buf.g2_alt3(), buf.g1_alt1())",
))


def codec_probes():
    for packet, decoder in (("MOVE_GAMECLICK", "MoveGameClick"), ("MOVE_MINIMAPCLICK", "MoveMinimapClick")):
        path = f"misc/user/{decoder}Decoder.kt"
        tail = (
            "minimapWidth:g1 minimapHeight:g1 cameraAngleY:g2 checkpoint1:g1 checkpoint2:g1 "
            "checkpoint3:g1 checkpoint4:g1 fineX:g2 fineZ:g2 checkpoint5:g1"
        ).split() if packet == "MOVE_MINIMAPCLICK" else []
        yield ("client_to_server", packet), (
            CodecProbe(path, ("x:g2Alt1", "z:g2Alt1", "keyCombination:g1Alt3", *tail), OLD_MOVEMENT),
            CodecProbe(path, ("x:g2", "z:g2Alt3", "keyCombination:g1Alt1", *tail), NEW_MOVEMENT),
        )
    yield ("server_to_client", "IF_OPENSUB"), (
        CodecProbe("interfaces/IfOpenSubDecoder.kt", ("interfaceId:g2Alt3", "combinedId:gCombinedIdAlt3", "type:g1"),
                   PythonProbe("api/player_output/interfaces.py", "build_if_open_sub", (
                       "buf.p2_alt3(interface_id)", "buf.p4_alt3(combined)", "buf.p1(sub_type)",
                   ))),
        CodecProbe("interfaces/IfOpenSubDecoder.kt", ("interfaceId:g2", "combinedId:gCombinedId", "type:g1Alt3"),
                   PythonProbe("net/interface_codecs.py", "open_sub", (
                       "buf.p2(interface_id)",
                       'buf.pdata(pack_combined(dest_interface, dest_component).to_bytes(4, "big"))',
                       "buf.p1_alt3(sub_type)",
                   ))),
    )
    yield ("server_to_client", "IF_SETEVENTS_V2"), (
        CodecProbe("interfaces/IfSetEventsV2Decoder.kt",
                   ("end:g2Alt2", "events2:g4", "events1:g4Alt2", "start:g2", "combinedId:gCombinedIdAlt3"),
                   PythonProbe("api/player_output/interfaces.py", "build_if_set_events_v2", (
                       "buf.p2_alt2(end)", "buf.p4(events2)", "buf.p4_alt2(events1)",
                       "buf.p2(start)", "buf.p4_alt3(combined)",
                   ))),
        CodecProbe("interfaces/IfSetEventsV2Decoder.kt",
                   ("events1:g4Alt2", "start:g2Alt2", "combinedId:gCombinedIdAlt1", "end:g2Alt1", "events2:g4Alt1"),
                   PythonProbe("net/interface_codecs.py", "set_events", (
                       "buf.p4_alt2(mask & 0xffffffff)", "buf.p2_alt2(start)",
                       'buf.pdata(pack_combined(interface_id, component_id).to_bytes(4, "little"))',
                       "buf.p2_alt1(end)", 'buf.pdata(((mask >> 32) & 0xffffffff).to_bytes(4, "little"))',
                   ))),
    )
    yield ("server_to_client", "VARP_LARGE"), (
        CodecProbe("varp/VarpLargeDecoder.kt", ("id:g2Alt2", "value:g4Alt1"),
                   PythonProbe("engine/game/varbits.py", "flush_changed", (
                       "buf.p2_alt2(varp_id)", "buf.p4_alt1(value)",
                   ))),
        CodecProbe("varp/VarpLargeDecoder.kt", ("value:g4Alt3", "id:g2Alt2"),
                   PythonProbe("net/state_codecs.py", "encode_varp", (
                       "buf.p4_alt3(value)", "buf.p2_alt2(varp_id)",
                   ))),
    )


def matches_python(source, probe):
    expected = [ast.dump(ast.parse(statement).body[0]) for statement in probe.statements]
    for function in ast.walk(ast.parse(source)):
        if not isinstance(function, ast.FunctionDef) or function.name != probe.function:
            continue
        for node in ast.walk(function):
            for _, statements in ast.iter_fields(node):
                if isinstance(statements, list):
                    for index in range(len(statements) - len(expected) + 1):
                        if [ast.dump(item) if isinstance(item, ast.AST) else item
                            for item in statements[index:index + len(expected)]] == expected:
                            return True
    return False


def rsprox_root(revision, flow):
    return f"protocol/osrs-{revision}/src/main/kotlin/net/rsprox/protocol/v{revision}/game/{flow}/decoder"


def upstream(tree, revision, flow, namespace):
    stem = f"{rsprox_root(revision, flow)}/prot/Game{namespace}Prot"
    return rsprox_catalogue(tree.read(stem + ".kt"), tree.read(stem + "Id.kt"), stem + ".kt")


def decoder_reads(source):
    return tuple(f"{name}:{method}" for name, method in re.findall(
        r"\bval\s+(\w+)\s*=\s*buffer\.(g\w*)\(\)", source,
    ))


def codec_result(probes, flow, old, target, python, python_paths):
    if probes is None:
        return {"status": "manual review", "reason": "No reviewed codec probe"}
    paths, signatures = [], []
    for (tree, revision), probe in zip((old, target), probes, strict=True):
        path = f"{rsprox_root(revision, flow)}/codec/{probe.decoder}"
        paths.append(path)
        signatures.append(decoder_reads(tree.read(path)) if path in tree.paths(path) else ())
    matched = [f"{probe.python.path}:{probe.python.function}"
               for probe in probes
               if probe.python.path in python_paths
               and matches_python(python.read(probe.python.path), probe.python)]
    names = [f"{probe.python.path}:{probe.python.function}" for probe in probes]
    if matched == [names[1]] and signatures[1] == probes[1].reads:
        status = "matches target"
    elif matched == [names[0]] and signatures[0] == probes[0].reads:
        status = "matches old"
    else:
        status = "manual review"
    return {
        "status": status, "old_source": paths[0], "target_source": paths[1],
        "old_reads": signatures[0], "target_reads": signatures[1],
        "python_candidates": names, "python_matches": matched,
    }


def signature(packet):
    return (packet.opcode, packet.length) if packet else None


def catalogue_status(old, target, python):
    if target is None:
        return "target absent" if python else "absent"
    if python is None:
        return "missing"
    if signature(python) == signature(target):
        return "matches target"
    if signature(python) == signature(old):
        return "matches old"
    return "differs from both"


def compare(old, target, python, python_catalogue_path, unsupported=(), aliases=None):
    source = python.read(python_catalogue_path)
    python_paths = python.paths()
    probes = dict(codec_probes())
    rows, issues = [], []
    aliases = aliases or {}
    for direction, (flow, namespace) in DIRECTIONS.items():
        decoder_directory = f"{rsprox_root(target[1], flow)}/codec"
        candidates = {}
        for path in sorted(target[0].paths(decoder_directory)):
            stem = Path(path).stem
            if stem.endswith("Decoder"):
                candidates.setdefault(stem.removesuffix("Decoder").lower(), []).append(path)
        before, before_issues = upstream(*old, flow, namespace)
        after, after_issues = upstream(*target, flow, namespace)
        actual, actual_issues = python_catalogue(source, f"{namespace}Prot", python_catalogue_path)
        for label, packets, errors in (("old", before, before_issues), ("target", after, after_issues),
                                       ("python", actual, actual_issues)):
            issues.extend(f"{direction} {label}: {issue}" for issue in (*errors, *collisions(packets)))
        mapped = {new: old_name for (side, old_name), new in aliases.items() if side == direction}
        for new, old_name in mapped.items():
            if old_name not in before or new not in after or old_name in after or new in before:
                raise ValueError(f"Invalid replacement mapping {direction}: {old_name} → {new}")
        for name in sorted((before.keys() | after.keys() | actual.keys()) - set(mapped.values())):
            old_name = mapped.get(name, name)
            prior, expected = before.get(old_name), after.get(name)
            found = actual.get(name)
            python_name = name
            if found is None and old_name != name:
                found = actual.get(old_name)
                if found:
                    python_name = old_name
            elif old_name != name and old_name in actual:
                issues.append(f"{direction} python: both {old_name} and {name} are declared")
            key = (direction, name)
            codec = codec_result(probes.get(key), flow, old, target, python, python_paths)
            if prior is None:
                change = "added" if expected else "python only"
            elif expected is None:
                change = "removed or renamed"
            else:
                changes = ["name"] if old_name != name else []
                if prior.opcode != expected.opcode:
                    changes.append("opcode")
                if prior.length != expected.length:
                    changes.append("length")
                if codec.get("old_reads") and codec.get("target_reads") and codec["old_reads"] != codec["target_reads"]:
                    changes.append("read layout")
                change = ", ".join(changes) or "catalogue unchanged"
            status = catalogue_status(prior, expected, found)
            if found and python_name != name and status == "matches target":
                status = "old name"
            if key in unsupported:
                action = "intentionally unsupported"
            elif status in {"missing", "matches old", "old name", "differs from both"}:
                action = "port or review catalogue"
            elif status == "target absent":
                action = "review replacement or Python extension"
            elif status == "absent":
                action = "review upstream removal or rename"
            elif codec["status"] == "matches old":
                action = "port codec"
            elif codec["status"] == "matches target":
                action = "review minimap telemetry" if name == "MOVE_MINIMAPCLICK" else "reviewed layout matches"
            else:
                action = "review codec"
            rows.append({
                "direction": direction, "name": name, "old_name": old_name, "python_name": python_name,
                "change": change, "catalogue": status,
                "old": asdict(prior) if prior else None, "target": asdict(expected) if expected else None,
                "python": asdict(found) if found else None, "codec": codec, "action": action,
                "decoder_candidates": candidates.get(name.replace("_", "").lower(), []),
                "decoder_directory": decoder_directory,
                "python_native_counterparts": [
                    f"{path}:{symbol}" for path, symbol in (
                        ("net/native_client_r243.py", "move_gameclick"),
                        ("net/protocol.py", "encode_game_click"),
                    ) if path in python_paths
                ] if name == "MOVE_GAMECLICK" else [],
            })
    return {
        "old_rsprox": {"commit": old[0].commit, "revision": old[1]},
        "target_rsprox": {"commit": target[0].commit, "revision": target[1]},
        "python_rs": {"commit": python.commit, "catalogue_path": python_catalogue_path},
        "issues": issues, "rows": rows,
    }


def markdown(report):
    lines = ["# Protocol comparison", ""]
    for key in ("old_rsprox", "target_rsprox", "python_rs"):
        source = report[key]
        revision = f" (revision {source['revision']})" if "revision" in source else ""
        lines.append(f"- {key} `{source['commit']}`{revision}")
    lines.extend(("", "Codec matches refer to reviewed wire layout probes. The minimap probe covers the movement prefix in Python.", ""))
    counts = Counter(row["action"] for row in report["rows"])
    lines.extend(f"- {action}: {count}" for action, count in sorted(counts.items()))
    if report["issues"]:
        lines.extend(("", "## Catalogue diagnostics", ""))
        lines.extend(f"- {issue}" for issue in report["issues"])
    lines.extend(("", "| Direction | Name | Change | Old | Target | Python | Catalogue | Codec | Action | Sources |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"))
    for row in report["rows"]:
        codes = [f"{row[k]['opcode']}/{row[k]['length']}" if row[k] else "—"
                 for k in ("old", "target", "python")]
        sources = [row[key]["source"] for key in ("old", "target", "python") if row[key]]
        codec = row["codec"]
        sources.extend(codec.get(key) for key in ("old_source", "target_source") if codec.get(key))
        sources.extend(codec.get("python_candidates", ()))
        if "target_source" not in codec and row["target"]:
            sources.extend(row["decoder_candidates"] or [row["decoder_directory"]])
        sources.extend(row["python_native_counterparts"])
        name = row["name"] if row["old_name"] == row["name"] else f"{row['old_name']} → {row['name']}"
        cols = [row["direction"], name, row["change"], *codes, row["catalogue"],
                codec["status"], row["action"], "<br>".join(f"`{path}`" for path in sources)]
        lines.append("| " + " | ".join(cols) + " |")
    lines.extend(("", "## Reviewed decoder reads", "",
                  "| Packet | Old field and transform | Target field and transform |",
                  "| --- | --- | --- |"))
    for row in report["rows"]:
        codec = row["codec"]
        if codec.get("old_reads") and codec.get("target_reads"):
            lines.append(f"| {row['name']} | {', '.join(codec['old_reads'])} | {', '.join(codec['target_reads'])} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rsprox", type=Path, required=True)
    parser.add_argument("--old-ref", required=True)
    parser.add_argument("--old-revision", type=int, required=True)
    parser.add_argument("--target-ref", required=True)
    parser.add_argument("--target-revision", type=int, required=True)
    parser.add_argument("--python-repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--python-ref", required=True)
    parser.add_argument("--python-catalogue", required=True)
    parser.add_argument("--unsupported", nargs=2, action="append", metavar=("DIRECTION", "NAME"), default=[])
    parser.add_argument("--alias", nargs=3, action="append", metavar=("DIRECTION", "OLD_NAME", "TARGET_NAME"), default=[])
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--old-dumps", type=Path, help="Old osrs-dumps directory for a combined audit")
    parser.add_argument("--target-dumps", type=Path, help="Target osrs-dumps directory for a combined audit")
    args = parser.parse_args(argv)
    if (args.old_dumps is None) != (args.target_dumps is None):
        parser.error("Supply --old-dumps and --target-dumps together.")
    aliases = {(direction, old): new for direction, old, new in args.alias}
    if (len(aliases) != len(args.alias)
            or len({(direction, new) for direction, _, new in args.alias}) != len(args.alias)):
        parser.error("Replacement mappings must be one-to-one in each direction.")
    if any(direction not in DIRECTIONS for direction, *_ in args.alias + args.unsupported):
        parser.error(f"Direction must be one of {', '.join(DIRECTIONS)}.")
    try:
        python = GitTree.resolve(args.python_repo, args.python_ref)
        report = compare(
            (GitTree.resolve(args.rsprox, args.old_ref), args.old_revision),
            (GitTree.resolve(args.rsprox, args.target_ref), args.target_revision),
            python, args.python_catalogue,
            {tuple(pair) for pair in args.unsupported}, aliases,
        )
        cache_markdown = ""
        if args.old_dumps is not None:
            from tools import cache_diff

            cache_report = cache_diff.audit(python, args.old_dumps, args.target_dumps)
            report["cache"] = cache_report
            if args.format == "markdown":
                cache_markdown = "\n" + cache_diff.markdown(cache_report)
    except (OSError, subprocess.CalledProcessError, KeyError, SyntaxError, StopIteration, ValueError) as exc:
        parser.error(f"Could not read the pinned protocol sources: {exc}")
    print(json.dumps(report, indent=2) if args.format == "json" else markdown(report) + cache_markdown, end="\n" if args.format == "json" else "")


if __name__ == "__main__":
    main()

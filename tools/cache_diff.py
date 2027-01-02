"""Audit Python_RS cache references against two decoded OSRS dump snapshots."""

import argparse
import ast
from collections import defaultdict
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
import subprocess

from api.parsers.dumps_loader import DumpsLoader
from api.parsers.entity_defs import _parse_config_dump
from tools.protocol_diff import GitTree


REFS = "api/config/refs.py"
INVENTORY = "engine/game/inv.py"
CLASSES = {
    "interfaces": "interface",
    "components": "component",
    "client_scripts": "clientscript",
    "varps": "varp",
    "varbits": "varbit",
}


@dataclass(frozen=True)
class Reference:
    kind: str
    name: str
    declared: int | tuple
    source: str
    key: str
    capacity: int | None = None


def assignments(nodes):
    for node in nodes:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            yield node.targets[0].id, node.value


def static_value(node, known):
    if isinstance(node, ast.Dict):
        return {static_value(key, known): static_value(value, known)
                for key, value in zip(node.keys, node.values, strict=True)}
    if isinstance(node, (ast.Name, ast.Attribute)):
        return known[ast.unparse(node)]
    return ast.literal_eval(node)


def inventory_sizes(expr, known, read):
    """Follow the cargo hold expansion in the selected Git tree without importing it."""
    sizes = {}
    for key, value in zip(expr.keys, expr.values, strict=True):
        if key is not None:
            sizes[static_value(key, known)] = static_value(value, known)
            continue
        expansion = re.fullmatch(r"dict\.fromkeys\(INV_CARGO_HOLD\.values\(\), (\d+)\)", ast.unparse(value))
        if not expansion or read is None:
            raise ValueError(f"Unsupported inventory expansion at {INVENTORY}:{value.lineno}")
        cargo = dict(assignments(ast.parse(read("api/sailing/cargo.py")).body))
        holds = re.fullmatch(
            r"MappingProxyType\(\{slot: (\d+) \+ slot for slot in range\((\d+), (\d+)\)\}\)",
            ast.unparse(cargo["INV_CARGO_HOLD"]),
        )
        if not holds:
            raise ValueError("Unsupported INV_CARGO_HOLD declaration")
        base, first, stop = map(int, holds.groups())
        if not 0 <= base + first < base + stop <= 65536:
            raise ValueError("Invalid cargo inventory range")
        sizes.update(dict.fromkeys(range(base + first, base + stop), int(expansion[1])))
    return sizes


def declarations(refs_source, inventory_source, inventory_symbols, *, read=None):
    tree = ast.parse(refs_source)
    top = dict(assignments(tree.body))
    aliases = ast.literal_eval(top["_INTERFACE_ALIASES"])
    known = {}
    refs = []
    for cls in tree.body:
        if not isinstance(cls, ast.ClassDef) or cls.name not in CLASSES:
            continue
        kind = CLASSES[cls.name]
        for name, expr in assignments(cls.body):
            key = f"{cls.name}.{name}"
            symbol = aliases.get(name, name) if kind == "interface" else name
            if kind == "component":
                if not isinstance(expr, ast.Call) or ast.unparse(expr.func) != "Comp" or expr.keywords:
                    raise ValueError(f"Unresolved component declaration {REFS}:{expr.lineno}")
                group, child, symbol = (static_value(arg, known) for arg in expr.args)
                value = (group, child)
            else:
                value = static_value(expr, known)
            known[name] = known[key] = value
            refs.append(Reference(kind, symbol, value, f"{REFS}:{expr.lineno}", key))
    frames = static_value(top["FRAME_TARGETS"], known)
    prefixes = static_value(top["_FRAME_IFACE_NAMES"], known)
    for group, children in frames.items():
        for name, child in children.items():
            refs.append(Reference("component", f"{prefixes[group]}:{name}", (group, child),
                                  f"{REFS}:{top['FRAME_TARGETS'].lineno}", "FRAME_TARGETS"))
    ids = {int(number): name for number, name, *_ in (
        line.split("\t") for line in inventory_symbols.splitlines() if "\t" in line
    )}
    known = {}
    for name, expr in assignments(ast.parse(inventory_source).body):
        if isinstance(expr, ast.Constant):
            known[name] = expr.value
        if name == "INV_SIZES":
            for number, size in inventory_sizes(expr, known, read).items():
                refs.append(Reference("inv", ids.get(number, str(number)), number, f"{INVENTORY}:{expr.lineno}", "INV_SIZES", size))
            break
    return refs


def callers(tree):
    """Index statically identifiable references by imported namespace and file."""
    result = defaultdict(set)
    try:
        files = tree.run("grep", "-l", "-F", "-e", "api.config", "-e", "engine.game.inv",
                         tree.commit, "--", "api", "content", "engine", "net", "game_server.py").splitlines()
    except subprocess.CalledProcessError as exc:
        if exc.returncode != 1:
            raise
        return {}
    for entry in files:
        path = entry.split(":", 1)[1]
        if not path.endswith(".py") or path in {REFS, INVENTORY}:
            continue
        source = tree.read(path)
        syntax = ast.parse(source)
        imports = {}
        for node in ast.walk(syntax):
            if isinstance(node, ast.ImportFrom):
                if node.module == "api.config":
                    imports.update((alias.asname or alias.name, "") for alias in node.names if alias.name == "refs")
                elif node.module == "api.config.refs":
                    imports.update((alias.asname or alias.name, alias.name) for alias in node.names)
                elif node.module == "engine.game.inv":
                    imports.update((alias.asname or alias.name, "INV_SIZES")
                                   for alias in node.names
                                   if alias.name in {"INV_SIZES", "inventory_size", "verify_inv_sizes"})
            elif isinstance(node, ast.Import):
                imports.update((alias.asname or alias.name, "")
                               for alias in node.names if alias.name == "api.config.refs")
        for node in ast.walk(syntax):
            if isinstance(node, ast.Attribute):
                parts = ast.unparse(node).split(".")
                for prefix, imported in imports.items():
                    root = prefix.split(".")
                    if parts[:len(root)] == root:
                        key = ".".join(filter(None, (imported, *parts[len(root):])))
                        if key.count(".") == 1:
                            result[key].add(f"{path}:{node.lineno}")
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                imported = imports.get(node.id)
                if imported in {"FRAME_TARGETS", "INV_SIZES"}:
                    result[imported].add(f"{path}:{node.lineno}")
    return {key: sorted(locations) for key, locations in result.items()}


def read_dump_varbits(loader):
    """Offline text comparison, including historical numeric parents and omitted bits."""
    definitions = {}

    def commit():
        if current is None or parent is None:
            return
        number = loader.varp_names.get(parent)
        if number is None:
            try:
                number = int(parent)
            except ValueError:
                return
        definitions[current] = (number, low, high)

    current = parent = None
    low = high = 0
    with (loader.path / "config/dump.varbit").open(encoding="utf-8") as source:
        for line in source:
            line = line.strip()
            if line.startswith("// "):
                commit()
                current = int(line[3:]) if line[3:].isdigit() else None
                parent = None
                low = high = 0
            elif line.startswith("basevar="):
                parent = line[8:]
            elif line.startswith("startbit="):
                low = int(line[9:])
            elif line.startswith("endbit="):
                high = int(line[7:])
    commit()
    return definitions


class Snapshot:
    def __init__(self, path):
        self.path = Path(path)
        required = (
            "symbols/interface.sym", "symbols/component.sym", "symbols/varp.sym", "symbols/varbit.sym",
            "symbols/clientscript.sym", "symbols/inv.sym", "config/dump.varbit", "config/dump.inv",
            "interface", "script",
        )
        for name in required:
            if not (self.path / name).exists():
                raise ValueError(f"Missing dump input {self.path / name}")
        self.loader = DumpsLoader(path)
        # These parsers only read source files. Avoid the runtime pickle cache.
        self.loader._load_variables(None)
        self.loader._load_symbols()
        self.loader._load_interface_names()
        self.loader.varbit_defs = read_dump_varbits(self.loader)
        self.loader._load_interfaces()
        self.inv = _parse_config_dump(self.path / "config/dump.inv")
        self.loader._load_inventory_names(None)
        self.inventory_names = self.loader.inv_names
        self.symbols = {
            "interface": self.loader.interface_names, "component": self.loader.component_ids,
            "varbit": self.loader.varbit_names, "varp": self.loader.varp_names,
            "clientscript": self.loader.client_script_names, "inv": self.inventory_names,
        }

    def metadata(self, kind, name, number):
        if kind == "varbit" and number in self.loader.varbit_defs:
            parent, start, end = self.loader.varbit_defs[number]
            return {"parent_varp": parent, "start_bit": start, "end_bit": end}
        if kind == "component" and number in self.loader.components:
            raw = self.loader.components[number].raw
            return {key: value for key, value in raw.items()
                    if key in {"type", "layer", "events", "clientcode"} or key.startswith(("on", "op"))}
        if kind == "clientscript":
            path = self.path / "script" / f"[clientscript,{name}].cs2"
            if path.is_file():
                script = self.loader._parse_cs2(path)
                if script and script.id == number:
                    return {"parameter_types": [kind for kind, _ in script.params]}
        if kind == "inv" and number in self.inv:
            raw_size = self.inv[number].raw.get("size")
            if raw_size is not None:
                return {"capacity": int(raw_size)}
        return None


def state(number):
    if number is None:
        return "missing"
    if number == -1 or isinstance(number, tuple) and any(part == -1 for part in number):
        return "unassigned"
    return "resolved"


def compare(old, target, references, uses):
    rows = []
    for ref in references:
        name = ref.name
        before = old.symbols[ref.kind].get(name)
        after = target.symbols[ref.kind].get(name)
        before_meta = old.metadata(ref.kind, name, before)
        after_meta = target.metadata(ref.kind, name, after)
        changes = []
        baseline_state, target_state = state(before), state(after)
        if baseline_state != target_state:
            changes.append(f"{baseline_state} to {target_state}")
        elif baseline_state == target_state == "resolved" and before != after:
            changes.append("ID changed")
        if ref.kind in {"varbit", "component", "clientscript", "inv"}:
            if before_meta is not None and after_meta is not None and before_meta != after_meta:
                changes.append("definition changed")
            elif target_state == "resolved" and (after_meta is None or (baseline_state == "resolved" and before_meta is None)):
                changes.append("definition needs review")
        if target_state != "resolved":
            action = target_state
        elif after != ref.declared:
            action = "update declaration"
        elif ref.capacity is not None and after_meta and ref.capacity != after_meta["capacity"]:
            action = "review capacity"
        elif any(change.startswith("definition") for change in changes):
            action = "review definition"
        else:
            action = "matches target"
        rows.append({
            **asdict(ref), "name": name, "old_id": before, "target_id": after,
            "old_definition": before_meta, "target_definition": after_meta, "changes": changes,
            "action": action, "callers": uses.get(ref.key, []),
        })
    return {
        "old_dumps": str(old.path), "target_dumps": str(target.path),
        "summary": dict(sorted(_counts(rows).items())), "rows": rows,
    }


def _counts(rows):
    counts = defaultdict(int)
    for row in rows:
        counts[row["action"]] += 1
    return counts


def audit(python, old_path, target_path):
    old = Snapshot(old_path)
    target = old if Path(old_path).resolve() == Path(target_path).resolve() else Snapshot(target_path)
    references = declarations(
        python.read(REFS), python.read(INVENTORY), python.read("data/osrs-dumps/symbols/inv.sym"),
        read=python.read,
    )
    report = compare(old, target, references, callers(python))
    return {"python_commit": python.commit, **report}


def _describe(number, definition):
    if number is None:
        return "—"
    return f"`{number}`" + (f" `{json.dumps(definition, sort_keys=True)}`" if definition is not None else "")


def markdown(report):
    lines = ["# Cache reference comparison", "",
             f"- Python_RS `{report['python_commit']}`",
             f"- Old dump `{report['old_dumps']}`",
             f"- Target dump `{report['target_dumps']}`", ""]
    lines.extend(f"- {label}: {count}" for label, count in report["summary"].items())
    lines.extend(("", "| Reference | Declared | Old | Target | Change | Action | Source and callers |",
                  "| --- | --- | --- | --- | --- | --- | --- |"))
    for row in report["rows"]:
        if row["action"] == "matches target" and not row["changes"]:
            continue
        columns = [
            f"{row['kind']} `{row['name']}`",
            _describe(row["declared"], {"capacity": row["capacity"]} if row["capacity"] is not None else None),
            _describe(row["old_id"], row["old_definition"]), _describe(row["target_id"], row["target_definition"]),
            ", ".join(row["changes"]) or "—", row["action"],
            "<br>".join(f"`{source}`" for source in [row["source"], *row["callers"]]),
        ]
        lines.append("| " + " | ".join(cell.replace("|", r"\|") for cell in columns) + " |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python-repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--python-ref", required=True)
    parser.add_argument("--old-dumps", type=Path, required=True)
    parser.add_argument("--target-dumps", type=Path, required=True)
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)
    try:
        report = audit(GitTree.resolve(args.python_repo, args.python_ref), args.old_dumps, args.target_dumps)
    except (OSError, ValueError, KeyError, SyntaxError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2) if args.format == "json" else markdown(report).rstrip())


if __name__ == "__main__":
    main()

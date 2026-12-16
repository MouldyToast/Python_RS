"""
entity_defs.py — NPC, item, and location definitions from osrs-dumps.

Parses the config dumps (same `// id` + `[sym_name]` + `key=value` section
format as dump.varbit) into runtime lookup tables:

    dump.npc   16,292 NPC definitions  — name, op1-op5, readyanim/walkanim,
                                          combat stats, vislevel, size
    dump.obj   33,736 item definitions — name, op/iop 1-5, desc (examine!),
                                          cost, wearpos, stackable
    dump.loc   62,193 loc definitions  — name, op1-op5, sizes
    dump.inv       ~100 inventories    — size (inventory=28, bank=...)

This is intentionally separate from dumps_loader.py: the game server needs
these at runtime for interaction dispatch (fast — 3 flat files), while
dumps_loader's full interface/script index is only needed at startup for
auto-handler generation.

Examine text: only items (dump.obj `desc=`) carry examine text in the
client cache. NPC and loc examine text is server-side data (rsmod ships
its own) — get_examine() falls back to "It's a <name>." for those.

Usage:
    defs = EntityDefs(r"D:\\rsprox-py\\osrs-dumps").load()
    npc = defs.npcs.get(0)              # Tool Leprechaun
    npc.name, npc.ops                   # "Tool Leprechaun", {1:"Talk-to",...}
    defs.get_examine("obj", 4)          # desc from dump.obj
"""

import logging
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

from api.locs.loc_pairs import build_loc_pairs

logger = logging.getLogger("rsprox.entities")


@dataclass
class EntityDef:
    """One entry from a config dump. Typed accessors over the raw fields."""
    id: int
    sym_name: str                    # "[farming_tools_leprechaun]"
    raw: dict = field(default_factory=dict)
    params: dict = field(default_factory=dict)
        # cache params: {"param_10": "5", ...} — kept separately because
        # `param=` lines repeat and would overwrite each other in raw.
        # Values stay raw strings (param_46 on NPCs is an obj NAME).

    @property
    def name(self):
        return self.raw.get("name", "null")

    @property
    def ops(self):
        """Right-click options {1: "Talk-to", ...} (op1-op5)."""
        out = {}
        for i in range(1, 6):
            v = self.raw.get(f"op{i}")
            if v:
                out[i] = v
        return out

    @property
    def iops(self):
        """Inventory options {1: "Eat", ...} (items only, iop1-iop5)."""
        out = {}
        for i in range(1, 6):
            v = self.raw.get(f"iop{i}")
            if v:
                out[i] = v
        return out

    @property
    def desc(self):
        return self.raw.get("desc")

    @property
    def category(self):
        return self.raw.get("category")

    def get_int(self, key, default=0):
        try:
            return int(self.raw.get(key, default))
        except (TypeError, ValueError):
            return default

    def param_int(self, param_id, default=0):
        """Integer cache param. param_id: int N or 'param_N' string.
        (combat.py: equipment bonuses, npc defence params, attackrate)"""
        key = param_id if isinstance(param_id, str) else f"param_{param_id}"
        try:
            return int(self.params.get(key, default))
        except (TypeError, ValueError):
            return default

    # NPC conveniences
    @property
    def vislevel(self):
        return self.get_int("vislevel", -1)

    @property
    def size(self):
        return self.get_int("size", 1)

    @property
    def readyanim(self):
        return self.raw.get("readyanim")

    @property
    def walkanim(self):
        return self.raw.get("walkanim")


def _parse_config_dump(path):
    """Parse a dump.* file → {id: EntityDef}. ~1s for the 62k loc file."""
    out = {}
    if not path.exists():
        logger.warning(f"missing {path}")
        return out
    cur = None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.startswith("// "):
                try:
                    cur = EntityDef(id=int(line[3:].strip()), sym_name="")
                    out[cur.id] = cur
                except ValueError:
                    cur = None
                continue
            if cur is None:
                continue
            line = line.strip()
            if not line:
                continue
            if line.startswith("[") and line.endswith("]"):
                cur.sym_name = line[1:-1]
                continue
            key, sep, val = line.partition("=")
            if sep:
                if key == "param":
                    # `param=param_N,value` repeats per entry — collect
                    # into cur.params instead of overwriting in raw.
                    comma = val.find(",")
                    if comma > 0:
                        cur.params[val[:comma]] = val[comma + 1:]
                    continue
                # Collect all model= lines for model-fingerprint pairing
                # (gates share identical model sets across named variants).
                if key == "model":
                    cur.raw.setdefault("_models", []).append(val)
                # Collect multiloc= entries: "index,loc_sym_name" repeats.
                if key == "multiloc":
                    cur.raw.setdefault("_multilocs", []).append(val)
                # repeated keys (recol1s etc.) — last wins, fine for our use
                cur.raw[key] = val
    return out


class EntityDefs:
    def __init__(self, dumps_path):
        self.path = Path(dumps_path)
        self.npcs = {}     # {id: EntityDef}
        self.objs = {}     # {id: EntityDef}  (items)
        self.locs = {}     # {id: EntityDef}
        self.invs = {}     # {id: EntityDef}

    def load(self):
        cfg = self.path / "config"
        self.npcs = _parse_config_dump(cfg / "dump.npc")
        self.objs = _parse_config_dump(cfg / "dump.obj")
        self.locs = _parse_config_dump(cfg / "dump.loc")
        self.__dict__.pop("loc_pairs", None)
        self.invs = _parse_config_dump(cfg / "dump.inv")
        # Reverse index: sym_name → ObjDef (for autocast enum resolution)
        self.objs_by_sym = {}
        for obj_id, defn in self.objs.items():
            if defn.sym_name:
                self.objs_by_sym[defn.sym_name] = defn
        logger.info(
            f"EntityDefs: {len(self.npcs)} npcs, {len(self.objs)} objs, "
            f"{len(self.locs)} locs, {len(self.invs)} invs"
        )
        return self

    @cached_property
    def loc_pairs(self):
        return build_loc_pairs(self.locs)

    def fmt(self, kind, entity_id, op=None):
        """Named logging, component_names.fmt style.

        fmt("npc", 0, 1) → "Tool Leprechaun (npc 0) — Talk-to"
        """
        table = getattr(self, kind + "s", {})
        d = table.get(entity_id)
        if d is None:
            return f"{kind} {entity_id}" + (f" op{op}" if op else "")
        s = f"{d.name} ({kind} {entity_id})"
        if op is not None:
            ops = d.iops if kind == "obj" and op in d.iops else d.ops
            optext = ops.get(op, f"op{op}")
            s += f" — {optext}"
        return s

    def get_examine(self, kind, entity_id):
        """Examine text. Items have real desc; NPCs/locs get a fallback."""
        table = getattr(self, kind + "s", {})
        d = table.get(entity_id)
        if d is None:
            return "It's... something. (unknown id)"
        if d.desc:
            return d.desc
        name = d.name if d.name != "null" else d.sym_name
        return f"It's a {name}." if name else "Nothing interesting happens."


if __name__ == "__main__":
    import sys, time
    logging.basicConfig(level=logging.INFO)
    t = time.time()
    defs = EntityDefs(sys.argv[1] if len(sys.argv) > 1 else "osrs-dumps").load()
    print(f"load: {time.time()-t:.2f}s")
    print(defs.fmt("npc", 0, 1))
    print(defs.fmt("npc", 0, 3))
    # Hans — find by name
    hans = [d for d in defs.npcs.values() if d.name == "Hans"]
    for h in hans[:2]:
        print(f"Hans → id {h.id}, ops {h.ops}, ready={h.readyanim}, "
              f"walk={h.walkanim}, vislevel={h.vislevel}")
    print("examine obj 4:", defs.get_examine("obj", 4))
    print("examine npc 0:", defs.get_examine("npc", 0))
    with_desc = sum(1 for d in defs.objs.values() if d.desc)
    print(f"items with examine text: {with_desc}")

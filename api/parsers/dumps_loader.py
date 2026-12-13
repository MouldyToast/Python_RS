"""
dumps_loader.py — Phase 1 of the osrs-dumps automation system.

Parses the Joshua-F/osrs-dumps repo (deobfuscated client dump) into
indexed Python structures:

  - symbols/*.sym        → name<->id maps (varp, varbit, varc, component,
                           interface, clientscript)
  - config/dump.varbit   → varbit → (parent varp, start bit, end bit)
  - interface/*.if3      → ComponentDef per component
  - script/*.cs2         → CS2Script per decompiled script, with varp
                           reads/writes, proc calls, event-handler
                           bindings, and vartransmit dependencies

Usage:
    loader = DumpsLoader(r"D:\\rsprox-py\\osrs-dumps")
    loader.load()
    comp = loader.components[(160, 28)]        # orbs:runbutton
    script = loader.scripts["orbs_toggle_runmode"]
    print(script.var_writes)                   # [("option_run", ...), ...]

No dependencies outside the stdlib. Load time ~2-5s for the full dump.
"""

import hashlib
import logging
import pickle
import re
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger("rsprox.dumps")


# -----------------------------------------------------------------------
# Data classes
# -----------------------------------------------------------------------

@dataclass
class ComponentDef:
    interface_id: int
    child_id: int
    name: str                       # local name from [brackets], e.g. "runbutton"
    type: str = ""                  # layer / graphic / text / rect / model / line
    events: int = 0
    ops: list = field(default_factory=list)      # ["Toggle Run", ...]
    onload: str = None              # raw "script_name(arg1, arg2)" string
    onop: str = None                # rarely set statically in .if3
    hide: bool = False
    layer: str = None               # parent component local name
    raw: dict = field(default_factory=dict)      # every key=value as-is

    @property
    def key(self):
        return (self.interface_id, self.child_id)

    @property
    def clickable(self):
        return bool(self.events & 2) or any(self.ops)


@dataclass
class SetonBinding:
    """One if_seton*/cc_seton* call inside a script."""
    kind: str           # "onop", "onvartransmit", "ontimer", ... (suffix after seton)
    cc: bool            # True for cc_seton* (dynamic child — no static component)
    handler: str        # script name, e.g. "orbs_toggle_runmode"
    handler_args: list  # raw arg strings inside handler(...)
    transmit_vars: list # varp names inside {...} (onvartransmit only)
    target: str         # raw second-arg text ("$component6", "event_com", ...) or None


@dataclass
class CS2Script:
    id: int
    name: str                       # "orbs_toggle_runmode"
    kind: str                       # "clientscript" or "proc"
    params: list                    # [("component", "$universe"), ("int", "$int0")]
    raw_text: str = ""
    var_writes: list = field(default_factory=list)   # [(name, rhs_text)]
    var_reads: list = field(default_factory=list)    # [name, ...]
    called_scripts: list = field(default_factory=list)  # [(name, [raw args])]
    bindings: list = field(default_factory=list)     # [SetonBinding, ...]


# -----------------------------------------------------------------------
# Loader
# -----------------------------------------------------------------------

_CONTROL_PREFIXES = ("if ", "if(", "} else", "else", "while ", "while(",
                     "switch_int", "switch_", "case ", "return", "def_")

_RE_VAR = re.compile(r"%(\w+)")
_RE_CALL = re.compile(r"~(\w+)(?:\(([^;]*?)\))?\s*[;,)]")
_RE_SETON = re.compile(
    r"(cc|if)_seton(\w+)\(\s*(?:\"([^\"]*)\"|null)\s*(?:,\s*([^)]+?)\s*)?\)"
)
_RE_HANDLER = re.compile(r"^(\w+)(?:\(([^)]*)\))?(?:\{([^}]*)\})?$")
_RE_SCRIPT_HEADER = re.compile(r"^\[(\w+),([^\]]+)\](?:\(([^)]*)\))?")
_RE_IF3_HEADER = re.compile(r"^//\s*(\d+):(\d+)\s*$")


class DumpsLoader:
    def __init__(self, dumps_path):
        self.path = Path(dumps_path)

        # Symbol tables
        self.varp_names = {}        # {"option_run": 173}
        self.varp_ids = {}          # {173: "option_run"}
        self.varbit_names = {}      # {"side_transparency": 4609}
        self.varbit_ids = {}        # {4609: "side_transparency"}
        self.varc_names = {}        # {"camera_zoom_small_min": 1338}
        self.varc_ids = {}
        self.script_names = {}      # {"orbs_toggle_runmode": 7557} (name w/o [type,])
        self.script_ids = {}        # {7557: "orbs_toggle_runmode"}
        self.client_script_names = {}  # Only [clientscript,...] symbols
        self.interface_names = {}   # {"orbs": 160} (merged 3 sym files)
        self.interface_ids = {}     # {160: "orbs"}
        self.component_names = {}   # {(160,28): "orbs:runbutton"}
        self.component_ids = {}     # {"orbs:runbutton": (160,28)}

        # Varbit definitions
        self.varbit_defs = {}       # {4609: (varp_id, start_bit, end_bit)}

        # Parsed content
        self.interfaces = {}        # {iface_id: {child_id: ComponentDef}}
        self.components = {}        # {(iface, child): ComponentDef}
        self.scripts = {}           # {(kind, name): CS2Script} — 824 names
                                    # exist as BOTH proc and clientscript
        self.script_by_id = {}      # {script_id: CS2Script}

        # Struct and enum configs (for dropdown detection)
        self.structs = {}           # {struct_id: {"param_1077": "56", ...}}
        self.enums = {}             # {enum_id: {"values": {0: "label", ...}}}

    # ------------------------------------------------------------------
    def load(self):
        cache_path = self.path / ".dumps_cache.pkl"
        if self._try_load_cache(cache_path):
            return self

        self._load_symbols()
        self._load_varbit_defs()
        self._load_interfaces()
        self._load_scripts()
        self._load_structs()
        self._load_enums()
        logger.info(
            f"DumpsLoader: {len(self.components)} components, "
            f"{len(self.scripts)} scripts, {len(self.varbit_defs)} varbits"
        )
        self._save_cache(cache_path)
        return self

    # ------------------------------------------------------------------
    # Pickle cache
    # ------------------------------------------------------------------
    _CACHE_FIELDS = (
        "varp_names", "varp_ids", "varbit_names", "varbit_ids",
        "varc_names", "varc_ids", "script_names", "script_ids",
        "client_script_names",
        "interface_names", "interface_ids", "component_names", "component_ids",
        "varbit_defs", "interfaces", "components", "scripts", "script_by_id",
        "structs", "enums",
    )

    def _dumps_fingerprint(self):
        """Hash of newest mtime across the four source dirs/files."""
        newest = 0.0
        for sub in ("symbols", "config", "interface", "script"):
            d = self.path / sub
            if d.is_dir():
                for f in d.iterdir():
                    t = f.stat().st_mtime
                    if t > newest:
                        newest = t
            elif d.is_file():
                newest = max(newest, d.stat().st_mtime)
        return str(newest)

    def _try_load_cache(self, cache_path):
        if not cache_path.exists():
            return False
        try:
            with open(cache_path, "rb") as f:
                blob = pickle.load(f)
            if blob.get("fingerprint") != self._dumps_fingerprint():
                logger.info("DumpsLoader: cache stale, rebuilding")
                return False
            for k in self._CACHE_FIELDS:
                setattr(self, k, blob[k])
            logger.info(
                f"DumpsLoader (cached): {len(self.components)} components, "
                f"{len(self.scripts)} scripts, {len(self.varbit_defs)} varbits"
            )
            return True
        except Exception as e:
            logger.warning(f"DumpsLoader: cache load failed ({e}), rebuilding")
            return False

    def _save_cache(self, cache_path):
        blob = {"fingerprint": self._dumps_fingerprint()}
        for k in self._CACHE_FIELDS:
            blob[k] = getattr(self, k)
        try:
            with open(cache_path, "wb") as f:
                pickle.dump(blob, f, protocol=pickle.HIGHEST_PROTOCOL)
            logger.info(f"DumpsLoader: cache saved to {cache_path}")
        except Exception as e:
            logger.warning(f"DumpsLoader: cache save failed ({e})")

    # ------------------------------------------------------------------
    # Symbols
    # ------------------------------------------------------------------
    def _sym_lines(self, filename):
        p = self.path / "symbols" / filename
        if not p.exists():
            logger.warning(f"missing {p}")
            return
        with open(p, encoding="utf-8") as f:
            for line in f:
                parts = line.rstrip("\n").split("\t")
                if len(parts) >= 2:
                    yield parts

    def _load_symbols(self):
        for parts in self._sym_lines("varp.sym"):
            vid, name = int(parts[0]), parts[1]
            self.varp_names[name] = vid
            self.varp_ids[vid] = name

        for parts in self._sym_lines("varbit.sym"):
            vid, name = int(parts[0]), parts[1]
            self.varbit_names[name] = vid
            self.varbit_ids[vid] = name

        for parts in self._sym_lines("varc.sym"):
            vid, name = int(parts[0]), parts[1]
            self.varc_names[name] = vid
            self.varc_ids[vid] = name

        for parts in self._sym_lines("clientscript.sym"):
            sid, bracketed = int(parts[0]), parts[1]
            # "[clientscript,orbs_init]" → "orbs_init"
            name = bracketed.strip("[]").split(",", 1)[-1]
            self.script_names[name] = sid
            self.script_ids[sid] = name
            if bracketed.startswith("[clientscript,"):
                self.client_script_names[name] = sid

        for symfile in ("interface.sym", "toplevelinterface.sym",
                        "overlayinterface.sym"):
            for parts in self._sym_lines(symfile):
                iid, name = int(parts[0]), parts[1]
                self.interface_names[name] = iid
                self.interface_ids[iid] = name

        for parts in self._sym_lines("component.sym"):
            key, name = parts[0], parts[1]
            if ":" not in key:
                continue
            iface_s, child_s = key.split(":", 1)
            k = (int(iface_s), int(child_s))
            self.component_names[k] = name
            self.component_ids[name] = k

    # ------------------------------------------------------------------
    # config/dump.varbit
    # ------------------------------------------------------------------
    def _load_varbit_defs(self):
        p = self.path / "config" / "dump.varbit"
        if not p.exists():
            logger.warning(f"missing {p}")
            return
        cur_id = None
        basevar = start = end = None
        with open(p, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("// "):
                    self._commit_varbit(cur_id, basevar, start, end)
                    try:
                        cur_id = int(line[3:])
                    except ValueError:
                        cur_id = None
                    basevar = start = end = None
                elif line.startswith("basevar="):
                    basevar = line[8:]
                elif line.startswith("startbit="):
                    start = int(line[9:])
                elif line.startswith("endbit="):
                    end = int(line[7:])
        self._commit_varbit(cur_id, basevar, start, end)

    def _commit_varbit(self, vid, basevar, start, end):
        if vid is None or basevar is None:
            return
        # basevar may be a name ("chat_filter_assist") or raw id
        varp_id = self.varp_names.get(basevar)
        if varp_id is None:
            try:
                varp_id = int(basevar)
            except ValueError:
                return
        self.varbit_defs[vid] = (varp_id, start or 0, end or 0)

    # ------------------------------------------------------------------
    # interface/*.if3
    # ------------------------------------------------------------------
    def _load_interfaces(self):
        for f in sorted((self.path / "interface").glob("*.if3")):
            self._parse_if3(f)

    def _parse_if3(self, path):
        cur = None
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.rstrip("\n")
                m = _RE_IF3_HEADER.match(line)
                if m:
                    iface, child = int(m.group(1)), int(m.group(2))
                    cur = ComponentDef(iface, child, name="")
                    self.components[(iface, child)] = cur
                    self.interfaces.setdefault(iface, {})[child] = cur
                    continue
                if cur is None:
                    continue
                line = line.strip()
                if not line:
                    continue
                if line.startswith("[") and line.endswith("]"):
                    cur.name = line[1:-1]
                    continue
                if "=" not in line:
                    continue
                key, _, val = line.partition("=")
                cur.raw[key] = val
                if key == "type":
                    cur.type = val
                elif key == "events":
                    try:
                        cur.events = int(val)
                    except ValueError:
                        pass
                elif key.startswith("op") and key[2:].isdigit():
                    cur.ops.append(val)
                elif key == "onload":
                    cur.onload = val
                elif key == "onop":
                    cur.onop = val
                elif key == "hide":
                    cur.hide = (val == "yes")
                elif key == "layer":
                    cur.layer = val

    # ------------------------------------------------------------------
    # script/*.cs2
    # ------------------------------------------------------------------
    def _load_scripts(self):
        for f in (self.path / "script").glob("*.cs2"):
            s = self._parse_cs2(f)
            if s:
                self.scripts[(s.kind, s.name)] = s
                self.script_by_id[s.id] = s

    def get_proc(self, name):
        """Resolve ~name — a proc call. Falls back to clientscript."""
        return (self.scripts.get(("proc", name))
                or self.scripts.get(("clientscript", name)))

    def get_clientscript(self, name):
        """Resolve a string handler name — a clientscript. Falls back to proc."""
        return (self.scripts.get(("clientscript", name))
                or self.scripts.get(("proc", name)))

    def _parse_cs2(self, path):
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        if len(lines) < 2:
            return None

        sid = -1
        if lines[0].startswith("// "):
            try:
                sid = int(lines[0][3:].strip())
            except ValueError:
                pass

        m = _RE_SCRIPT_HEADER.match(lines[1])
        if not m:
            return None
        kind, name, params_raw = m.group(1), m.group(2), m.group(3) or ""

        params = []
        for p in params_raw.split(","):
            p = p.strip()
            if not p:
                continue
            bits = p.split()
            if len(bits) == 2:
                params.append((bits[0], bits[1]))   # ("component", "$universe")

        script = CS2Script(id=sid, name=name, kind=kind, params=params,
                           raw_text=text)
        self._parse_cs2_body(script, lines[2:])
        return script

    def _parse_cs2_body(self, script, body_lines):
        seen_reads = set()
        for line in body_lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("//"):
                continue

            # seton* bindings (may appear on control-flow lines too)
            for m in _RE_SETON.finditer(stripped):
                cc = (m.group(1) == "cc")
                kind = m.group(2)                 # "op", "vartransmit", ...
                handler_str = m.group(3)          # None for null
                target = (m.group(4) or "").strip() or None
                if handler_str:
                    hm = _RE_HANDLER.match(handler_str)
                    if hm:
                        script.bindings.append(SetonBinding(
                            kind=kind, cc=cc,
                            handler=hm.group(1),
                            handler_args=_split_args(hm.group(2) or ""),
                            transmit_vars=[v.strip() for v in
                                           (hm.group(3) or "").split(",")
                                           if v.strip()],
                            target=target,
                        ))

            # proc calls
            for m in _RE_CALL.finditer(stripped + ";"):
                script.called_scripts.append(
                    (m.group(1), _split_args(m.group(2) or "")))

            # varp/varbit/varc reads & writes
            is_control = stripped.startswith(_CONTROL_PREFIXES)
            if not is_control and " = " in stripped:
                lhs, _, rhs = stripped.partition(" = ")
                for vm in _RE_VAR.finditer(lhs):
                    script.var_writes.append((vm.group(1), rhs.rstrip(";")))
                for vm in _RE_VAR.finditer(rhs):
                    n = vm.group(1)
                    if n not in seen_reads:
                        seen_reads.add(n)
                        script.var_reads.append(n)
            else:
                for vm in _RE_VAR.finditer(stripped):
                    n = vm.group(1)
                    if n not in seen_reads:
                        seen_reads.add(n)
                        script.var_reads.append(n)

    # ------------------------------------------------------------------
    # Name resolution helpers
    # ------------------------------------------------------------------
    def _load_structs(self):
        """Parse dump.struct → {struct_id: {param_name: value_str}}."""
        path = self.path / "config" / "dump.struct"
        if not path.exists():
            return
        current_id = None
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("// "):
                    try:
                        current_id = int(line[3:])
                        self.structs.setdefault(current_id, {})
                    except ValueError:
                        current_id = None
                elif line.startswith("param=") and current_id is not None:
                    # param=param_1077,56
                    rest = line[6:]
                    comma = rest.find(",")
                    if comma > 0:
                        self.structs[current_id][rest[:comma]] = rest[comma+1:]
        logger.info(f"DumpsLoader: {len(self.structs)} structs loaded")

    def _load_enums(self):
        """Parse dump.enum → {enum_id: {"values": {int_key: str_label}}}."""
        path = self.path / "config" / "dump.enum"
        if not path.exists():
            return
        current_id = None
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("// "):
                    try:
                        current_id = int(line[3:])
                        self.enums[current_id] = {"values": {},
                                                  "str_values": {}}
                    except ValueError:
                        current_id = None
                elif line.startswith("val=") and current_id is not None:
                    # val=0,Depends on combat levels
                    rest = line[4:]
                    comma = rest.find(",")
                    if comma > 0:
                        try:
                            k = int(rest[:comma])
                            self.enums[current_id]["values"][k] = rest[comma+1:]
                        except ValueError:
                            # obj-keyed enums (inputtype=obj), e.g.
                            # rune_compact_ids (55): val=airrune,1
                            self.enums[current_id]["str_values"][
                                rest[:comma]] = rest[comma+1:]
        logger.info(f"DumpsLoader: {len(self.enums)} enums loaded")

    def resolve_enum(self, name):
        """'enum_3991' → 3991, else None."""
        if name and name.startswith("enum_"):
            try:
                return int(name[5:])
            except ValueError:
                pass
        return None

    def resolve_var(self, name):
        """Resolve a %name to ("varp"|"varbit"|"varc", id) or (None, None).

        Varbits resolve to (varbit, id); use varbit_defs for the parent varp.
        """
        if name in self.varp_names:
            return ("varp", self.varp_names[name])
        if name in self.varbit_names:
            return ("varbit", self.varbit_names[name])
        if name in self.varc_names:
            return ("varc", self.varc_names[name])
        return (None, None)

    def resolve_component_ref(self, ref):
        """'orbs:runbutton' → (160, 28), else None."""
        return self.component_ids.get(ref)

    def interface_id_for(self, name_or_id):
        if isinstance(name_or_id, int):
            return name_or_id
        return self.interface_names.get(name_or_id)


def _split_args(argstr):
    """Split a comma-separated arg list, ignoring commas inside quotes/parens."""
    args, depth, cur, in_str = [], 0, "", False
    for ch in argstr:
        if ch == '"':
            in_str = not in_str
        if not in_str:
            if ch in "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif ch == "," and depth == 0:
                args.append(cur.strip())
                cur = ""
                continue
        cur += ch
    if cur.strip():
        args.append(cur.strip())
    return args


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)
    loader = DumpsLoader(sys.argv[1] if len(sys.argv) > 1 else "osrs-dumps")
    loader.load()
    # Smoke test: the run button chain
    print("orbs:runbutton →", loader.component_ids.get("orbs:runbutton"))
    print("option_run →", loader.varp_names.get("option_run"))
    print("side_transparency →", loader.varbit_names.get("side_transparency"),
          "def:", loader.varbit_defs.get(loader.varbit_names.get("side_transparency")))
    s = loader.get_proc("orbs_toggle_runmode")
    print("orbs_toggle_runmode writes:", s.var_writes if s else None)

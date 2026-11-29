"""
drop_roll.py - NPC drop table registry + roll engine (Sitting B of
drops_master_plan_v1 §5-6).

Install as: api/npc/drop_roll.py

Data flow:
  content/npcs/*.py `drops` dicts  ──┐
  content/drops/shared_tables.py   ──┼─► register_drops() at startup
  obj.sym (via sym_resolve._sym)   ──┘        │ resolves names → ids,
                                              │ parses counts, validates
                                              ▼
        DROP_TABLES {npc_id: resolved}   SHARED {name: resolved}
                                              │
  combat_pvn._start_death ──► roll_drops(npc_id, rng) ─► [(obj_id, n)]
                     (falls back to the param_46 path when the npc has
                      no registered table - unchanged legacy behavior)

Roll mechanics (OpenRune verbatim, master plan §6):
  weighted:  roll = rng.randrange(total or sum_of_weights); walk
             cumulative weights; land past the last entry = nothing
             (the wiki's implicit-nothing gap).
  chance:    rng.randrange(den) < num  (pre_roll / separate_rolls /
             tertiary - each entry independent).
  shared:    a main entry {"shared": name} rolls SHARED[name] with the
             same weighted mechanic; gem nests megaRare, rareDrop nests
             gem + megaRare (max depth 3 by data, not recursion).

Deferred hooks (master plan §8) carried inert and IGNORED here:
  "condition" (wilderness / underground / overworld), "clue" tier
  transform, "rolls", "noted" (informational - the file already names
  the cert obj), "brimstone_key_roll" flags, "dropversion_only".

Count grammar (parsed once at registration):
  7          fixed
  "75..99"   uniform inclusive range
  "1;5;10"   pick one
"""

import logging
import random

logger = logging.getLogger(__name__)

__all__ = [
    "DROP_TABLES",
    "SHARED",
    "register_drops",
    "roll_drops",
]

# {npc_id: resolved drops dict} - populated by register_drops at
# startup (npc_content_loader duty c). Empty = no file drops anywhere.
DROP_TABLES: dict = {}

# {name: resolved shared table} - the 8-table OpenRune vocabulary from
# content/drops/shared_tables.py, obj names resolved once.
SHARED: dict = {}

_IGNORED_ENTRY_KEYS = frozenset((
    "noted", "clue", "condition", "rolls", "dropversion_only"))
_FLAG_KEYS = frozenset((
    "brimstone_key_roll", "brimstone_key_roll_konar_bonus"))


def _parse_count(v, where, errors):
    """int | 'lo..hi' | 'a;b;c' → ('fixed', n) | ('range', lo, hi) |
    ('choice', [ints]). Malformed → error + ('fixed', 1)."""
    if isinstance(v, int):
        return ("fixed", v)
    if isinstance(v, str):
        if v.isdigit():                 # "2" - shared-count pos2 form
            return ("fixed", int(v))
        if ".." in v:
            lo, _, hi = v.partition("..")
            if lo.isdigit() and hi.isdigit() and int(lo) <= int(hi):
                return ("range", int(lo), int(hi))
        elif ";" in v:
            parts = [p.strip() for p in v.split(";")]
            if parts and all(p.isdigit() for p in parts):
                return ("choice", [int(p) for p in parts])
    errors.append(f"{where}: bad count {v!r}")
    return ("fixed", 1)


def _resolve_obj(name, obj_ids, where, errors):
    """'obj.big_bones' → id via obj.sym. None on failure (error
    recorded - startup ERROR discipline, same as spec RSCM)."""
    if not isinstance(name, str) or not name.startswith("obj."):
        errors.append(f"{where}: obj must be an 'obj.*' name, "
                      f"got {name!r}")
        return None
    oid = obj_ids.get(name[4:])
    if oid is None:
        errors.append(f"{where}: {name} not in obj.sym")
    return oid


def _resolve_chance_rows(rows, obj_ids, where, errors):
    out = []
    for i, row in enumerate(rows):
        w = f"{where}[{i}]"
        oid = _resolve_obj(row.get("obj"), obj_ids, w, errors)
        if oid is None:
            continue
        num, den = row.get("num"), row.get("den")
        if not (isinstance(num, int) and isinstance(den, int)
                and 0 < num <= den):
            errors.append(f"{w}: bad chance {num!r}/{den!r}")
            continue
        out.append({"obj": oid, "num": num, "den": den,
                    "count": _parse_count(row.get("count", 1), w, errors)})
    return out


def _resolve_weighted_entries(entries, obj_ids, where, errors,
                              shared_names):
    out = []
    for i, row in enumerate(entries):
        w = f"{where}[{i}]"
        weight = row.get("weight")
        if not isinstance(weight, int) or weight <= 0:
            errors.append(f"{w}: bad weight {weight!r}")
            continue
        if row.get("nothing"):
            out.append({"nothing": True, "weight": weight})
            continue
        if "shared" in row:
            name = row["shared"]
            if name not in shared_names:
                errors.append(f"{w}: unknown shared table {name!r} - "
                              f"vocabulary is {sorted(shared_names)}")
                continue
            ref = {"shared": name, "weight": weight}
            if row.get("count") is not None:
                ref["count"] = _parse_count(row["count"], w, errors)
            out.append(ref)
            continue
        oid = _resolve_obj(row.get("obj"), obj_ids, w, errors)
        if oid is None:
            continue
        out.append({"obj": oid, "weight": weight,
                    "count": _parse_count(row.get("count", 1), w, errors)})
    return out


def _resolve_table(drops, obj_ids, where, errors, shared_names):
    """One per-NPC `drops` dict → resolved form. Unknown top-level keys
    outside the closed vocabulary are startup errors."""
    known = {"always", "pre_roll", "main", "tertiary"} | _FLAG_KEYS
    for k in drops:
        if k not in known:
            errors.append(f"{where}: unknown drops key {k!r} - "
                          f"vocabulary is {sorted(known)}")
    out = {}
    if drops.get("always"):
        rows = []
        for i, row in enumerate(drops["always"]):
            w = f"{where}.always[{i}]"
            oid = _resolve_obj(row.get("obj"), obj_ids, w, errors)
            if oid is not None:
                rows.append({"obj": oid, "count": _parse_count(
                    row.get("count", 1), w, errors)})
        out["always"] = rows
    if drops.get("pre_roll"):
        out["pre_roll"] = _resolve_chance_rows(
            drops["pre_roll"], obj_ids, f"{where}.pre_roll", errors)
    main = drops.get("main")
    if main:
        total = main.get("total")
        entries = _resolve_weighted_entries(
            main.get("entries", []), obj_ids, f"{where}.main.entries",
            errors, shared_names)
        wsum = sum(e["weight"] for e in entries)
        if not isinstance(total, int) or total <= 0:
            errors.append(f"{where}.main: bad total {total!r}")
            total = wsum or 1
        elif wsum > total:
            errors.append(f"{where}.main: weights sum {wsum} > total "
                          f"{total}")
        rolls = main.get("rolls", 1)
        if not isinstance(rolls, int) or rolls < 1:
            errors.append(f"{where}.main: bad roll count {rolls!r}")
            rolls = 1
        rmain = {"total": total, "entries": entries, "rolls": rolls}
        if main.get("separate_rolls"):
            rmain["separate_rolls"] = _resolve_chance_rows(
                main["separate_rolls"], obj_ids,
                f"{where}.main.separate_rolls", errors)
        out["main"] = rmain
    if drops.get("tertiary"):
        out["tertiary"] = _resolve_chance_rows(
            drops["tertiary"], obj_ids, f"{where}.tertiary", errors)
    return out


def _resolve_shared(tables, obj_ids, errors):
    """content/drops/shared_tables.TABLES → SHARED. `total: None`
    means roll sum-of-weights (OpenRune `total or sum`)."""
    resolved = {}
    for name, table in tables.items():
        where = f"shared_tables.{name}"
        entries = _resolve_weighted_entries(
            table.get("entries", []), obj_ids, where, errors,
            shared_names=set(tables))
        total = table.get("total")
        if total is None:
            total = sum(e["weight"] for e in entries)
        resolved[name] = {"total": total, "entries": entries}
    return resolved


def register_drops(server, jobs, errors):
    """Loader duty (c): resolve and register per-NPC drop tables.

    jobs - [(modname, drops_dict, npc_ids)] collected from the
    content/npcs walk. Appends to the loader's `errors` (startup ERROR
    discipline: unresolvable names abort startup, never a silent
    skip). Later files win id collisions with a warning (same rule as
    spec registration).
    """
    from api.parsers.sym_resolve import _sym
    obj_ids, _ = _sym(server, "obj.sym")
    if not obj_ids:
        errors.append("drop_roll: obj.sym unavailable - cannot "
                      "resolve drop tables")
        return 0

    global SHARED
    if not SHARED:
        try:
            from content.drops.shared_tables import TABLES
        except ImportError as e:
            errors.append(f"drop_roll: content/drops/shared_tables.py "
                          f"missing: {e}")
            return 0
        SHARED = _resolve_shared(TABLES, obj_ids, errors)

    registered = 0
    for modname, drops, npc_ids in jobs:
        short = modname.rsplit(".", 1)[-1]
        if not isinstance(drops, dict):
            errors.append(f"{short}: drops must be a dict, "
                          f"got {type(drops).__name__}")
            continue
        if not drops:                   # hand-emptied = "no drops";
            logger.warning(f"drop_roll: {short} carries an empty "
                           f"drops dict - skipped")
            continue
        table = _resolve_table(drops, obj_ids, f"{short}.drops",
                               errors, shared_names=set(SHARED))
        if not table:
            continue
        for npc_id in npc_ids:
            if npc_id in DROP_TABLES:
                logger.warning(f"drop_roll: npc {npc_id} drops "
                               f"re-registered by {short} (later file "
                               f"wins)")
            DROP_TABLES[npc_id] = table
            registered += 1
    return registered


# ── Roll engine ──────────────────────────────────────────────────────

def _roll_count(spec, rng):
    kind = spec[0]
    if kind == "fixed":
        return spec[1]
    if kind == "range":
        return rng.randint(spec[1], spec[2])
    return rng.choice(spec[1])          # choice


def _roll_weighted(table, rng, out, count_override=None):
    """One weighted roll. Landing past the cumulative sum (the
    declared-total gap) or on a nothing entry drops nothing. Shared
    refs cascade (gem → megaRare, rareDrop → gem → megaRare)."""
    roll = rng.randrange(table["total"])
    cumulative = 0
    for entry in table["entries"]:
        cumulative += entry["weight"]
        if roll >= cumulative:
            continue
        if "nothing" in entry:
            return
        if "shared" in entry:
            _roll_weighted(SHARED[entry["shared"]], rng, out,
                           count_override=entry.get("count"))
            return
        count_spec = count_override or entry["count"]
        out.append((entry["obj"], _roll_count(count_spec, rng)))
        return
    # roll >= cumulative sum: implicit nothing (wiki /total gap)


def _roll_chances(rows, rng, out):
    for row in rows:
        if rng.randrange(row["den"]) < row["num"]:
            out.append((row["obj"], _roll_count(row["count"], rng)))


def roll_drops(npc_id, rng=random):
    """Roll the registered table for one kill.

    Returns [(obj_id, count)] - empty list when the npc has no
    registered table (caller falls back to the param_46 path) or when
    every roll came up nothing. Phase order per master plan §6."""
    table = DROP_TABLES.get(npc_id)
    if table is None:
        return []
    out = []
    for row in table.get("always", ()):
        out.append((row["obj"], _roll_count(row["count"], rng)))
    _roll_chances(table.get("pre_roll", ()), rng, out)
    main = table.get("main")
    if main:
        for _ in range(main.get("rolls", 1)):
            _roll_weighted(main, rng, out)
        _roll_chances(main.get("separate_rolls", ()), rng, out)
    _roll_chances(table.get("tertiary", ()), rng, out)
    return out


# ── Distribution self-test (master plan §7 step 5) ───────────────────

if __name__ == "__main__":
    import ast
    import sys
    from pathlib import Path

    if len(sys.argv) != 4:
        print("usage: drop_roll.py <npc_file.py> <shared_tables.py> "
              "<obj.sym>")
        sys.exit(2)

    npc_file, shared_file, sym_file = map(Path, sys.argv[1:])

    obj_by_name, obj_by_id = {}, {}
    for line in sym_file.read_text().splitlines():
        parts = line.split("\t")
        if len(parts) >= 2 and parts[0].isdigit():
            obj_by_name[parts[1]] = int(parts[0])
            obj_by_id[int(parts[0])] = parts[1]

    ns = {}
    exec(shared_file.read_text(), ns)
    errors = []
    SHARED = _resolve_shared(ns["TABLES"], obj_by_name, errors)

    tree = ast.parse(npc_file.read_text())
    fns = {}
    exec(compile(ast.Module(
        body=[n for n in tree.body if isinstance(n, ast.Assign)
              and getattr(n.targets[0], "id", "") == "drops"],
        type_ignores=[]), str(npc_file), "exec"), fns)
    table = _resolve_table(fns["drops"], obj_by_name, npc_file.stem,
                           errors, shared_names=set(SHARED))
    if errors:
        for e in errors:
            print("RESOLVE ERROR:", e)
        sys.exit(1)
    DROP_TABLES[0] = table

    N = 200_000
    rng = random.Random(239)
    from collections import Counter
    seen = Counter()
    always_hits = Counter()
    for _ in range(N):
        for oid, cnt in roll_drops(0, rng):
            seen[oid] += 1
    for row in table.get("always", ()):
        always_hits[row["obj"]] = seen[row["obj"]]

    fails = []
    for row in table.get("always", ()):
        if seen[row["obj"]] < N:
            fails.append(f"always {obj_by_id[row['obj']]}: "
                         f"{seen[row['obj']]}/{N}")

    def check(label, oid, p):
        exp = N * p
        sd = (N * p * (1 - p)) ** 0.5
        got = seen[oid]
        # always-entries overlap main/tertiary counts; skip those
        if any(r["obj"] == oid for r in table.get("always", ())):
            return
        ok = abs(got - exp) <= 3 * sd + 1
        print(f"  {'ok ' if ok else 'FAIL'} {label:45s} "
              f"exp {exp:9.1f}  got {got:7d}  (3sd {3*sd:7.1f})")
        if not ok:
            fails.append(label)

    main = table.get("main")
    if main:
        print(f"main total {main['total']}:")
        # duplicate-obj rows (five coins entries at different counts)
        # share one counter - aggregate their weights before checking.
        # Shared refs cascade (herb/gem/rareDrop → items): fold each
        # shared table's per-item probability in recursively so the
        # expectation is exact, not just the direct-entry weight.
        def table_probs(t):
            probs = Counter()
            for e in t["entries"]:
                p = e["weight"] / t["total"]
                if "obj" in e:
                    probs[e["obj"]] += p
                elif "shared" in e:
                    for oid, sp in table_probs(SHARED[e["shared"]]).items():
                        probs[oid] += p * sp
            return probs
        for oid, p in table_probs(main).items():
            check(obj_by_id[oid], oid, p)
        for e in main.get("separate_rolls", ()):
            check(f"separate {obj_by_id[e['obj']]}", e["obj"],
                  e["num"] / e["den"])
    for phase in ("pre_roll", "tertiary"):
        rows = table.get(phase, ())
        if rows:
            print(f"{phase}:")
            for e in rows:
                check(f"{phase} {obj_by_id[e['obj']]}", e["obj"],
                      e["num"] / e["den"])

    shared_total = sum(1 for oid in seen
                       if not any(
                           ("obj" in e and e["obj"] == oid)
                           for e in (main or {}).get("entries", ()))
                       and not any(r["obj"] == oid for r in
                                   table.get("always", ())))
    print(f"\n{N} kills, {len(seen)} distinct items "
          f"(incl. shared-table cascade items)")
    if fails:
        print("FAILURES:", fails)
        sys.exit(1)
    print("distribution OK - all frequencies within 3 sigma, "
          "always-drops on every kill")

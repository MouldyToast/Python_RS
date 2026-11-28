"""
content/generic/locs/loc_pairs.py — loc pair discovery library.

NOT a plugin — pure discovery + classification, consumed by three
plugins that each own one concern:

  doors.py        door bucket      → merged into door_mechanics.DOOR_PAIRS
  ladders.py      climb bucket     → runtime cross-area partner check
  transitions.py  transition bucket → keyed Enter/Exit/Pull handlers

get_pairs(server) is memoized, so consumer plugin load order is
irrelevant — first caller builds, the rest read.

Discovery methods (ported unchanged from paired_transitions.py):
  1. Internal name matching — suffix pairs like foo_bottom ↔ foo_top.
  2. Consecutive ID matching — adjacent loc IDs with complementary ops.
  3. Model fingerprint matching — gates sharing model sets.
  4. Trapdoor→ladder linking — open trapdoors (Climb-down + Close) to
     their underground ladder at id+1/id+2.  The reverse pair
     (ladder→trapdoor) points at the multiloc BASE id when the open
     trapdoor is a multiloc-resolved variant (e.g. 5492
     ham_multi_trapdoor, 18120) — resolved variants aren't physically
     placed, so find_partner_pos can only locate the base in
     loc_angles.  The resolved→base map is inverted from
     server.interactions._multiloc_table, which game_server populates
     before plugin startup.

OpenRune discovers nothing at runtime — door pairs come from the
next_loc_stage param and ladders/transitions are individual content
scripts.  Auto-discovery is this module's value-add; the buckets keep
it from leaking across concern boundaries again.
"""

import logging
from collections import namedtuple

logger = logging.getLogger("rsprox.content.loc_pairs")

# ── Pairing rules (from transition_scanner_v1.py, validated) ─────

NAME_SUFFIX_PAIRS = [
    # ── Level transitions (vertical) ────────────────────────
    ("", "_top"),
    ("", "top"),
    ("_bottom", "_top"),
    ("_base", "_top"),
    ("_down", "_up"),
    ("bottom", "top"),
    ("_ground", "_upper"),
    ("_lower", "_upper"),
    ("ladder", "laddertop"),
    ("stairs", "stairstop"),
    # ── Area transitions (horizontal) ───────────────────────
    ("_enter", "_exit"),
    ("_entrance", "_exit"),
    ("_entrance", ""),
    ("_exit", ""),
    ("_entry", "_exit"),
    ("_entry", ""),
    ("entrance", "exit"),
    ("_in", "_out"),
    ("_inside", "_outside"),
    ("_outside", "_inside"),
    ("inlever", "outlever"),
    ("_start", "_end"),
    ("_front", "_back"),
    ("_crack", ""),
    ("_hole", ""),
    ("_tunnel", ""),
    ("_shortcut", ""),
    # ── Door / gate state pairs ─────────────────────────────
    ("_closed", "_open"),
    ("_open", ""),
    ("_left", "_right"),
    # PREFIX-style: castledoor → opencastledoor (14 pairs)
    ("", "open"),
    # Mirror variants (Pest Control walls, Slayer Tower, etc.)
    ("_mirror", "_open"),
    # Locked → open (prison bars, quest doors)
    ("_locked", "_open"),
]

UP_OPS = {"Climb-up", "Go-up", "Crawl-up"}
DOWN_OPS = {"Climb-down", "Go-down", "Descend", "Jump-down", "Crawl-down"}

# Ops handled by transitions.py keyed handlers — everything that is a
# transition but NOT a climb (ladders.py) and NOT Open/Close (doors.py
# via door_mechanics).
TRANSITION_ONLY_OPS = {
    "Climb", "Enter", "Exit", "Pull",
    "Crawl-through", "Squeeze-through",
    "Walk-up", "Walk-down",
}

# Full op set used for pair DISCOVERY.  Open/Close included so suffix
# matching finds door/gate/trapdoor pairs — they classify into the
# door bucket, never into keyed handlers.
_TRANSITION_OPS = UP_OPS | DOWN_OPS | TRANSITION_ONLY_OPS | {
    "Open", "Close",
}

# Dungeon surface↔underground offset (verified by transition scanner:
# entrance at Z=2703 maps to exit at Z=9103, delta = 6400 exactly).
_DUNGEON_Z_OFFSET = 6400


# ── Pair discovery ───────────────────────────────────────────────

def _build_name_pairs(loc_defs, pairs):
    """Match loc sym_names via NAME_SUFFIX_PAIRS.  Bidirectional."""
    name_to_id = {}
    for loc_id, defn in loc_defs.items():
        if defn.sym_name:
            name_to_id[defn.sym_name] = loc_id

    count = 0
    for suffix_a, suffix_b in NAME_SUFFIX_PAIRS:
        for name, loc_id in name_to_id.items():
            if suffix_a == "":
                partner_name = name + suffix_b
            elif name.endswith(suffix_a):
                partner_name = name[:-len(suffix_a)] + suffix_b
            else:
                continue
            partner_id = name_to_id.get(partner_name)
            if partner_id is None or partner_id == loc_id:
                continue
            # Only pair if at least one side has a transition op.
            op_a = loc_defs[loc_id].ops.get(1, "")
            op_b = loc_defs[partner_id].ops.get(1, "")
            if op_a not in _TRANSITION_OPS and op_b not in _TRANSITION_OPS:
                continue
            # First match wins — don't overwrite earlier (more specific)
            # suffix pattern results.
            if loc_id not in pairs:
                pairs[loc_id] = partner_id
                count += 1
            if partner_id not in pairs:
                pairs[partner_id] = loc_id
                count += 1

    # PREFIX scan: openFOO → FOO (bankdoor_l ↔ openbankdoor_l, etc.)
    # The suffix ("", "open") only appends; this handles prepend.
    for name, loc_id in name_to_id.items():
        if not name.startswith("open") or len(name) <= 4:
            continue
        base_name = name[4:]  # strip "open" prefix
        partner_id = name_to_id.get(base_name)
        if partner_id is None or partner_id == loc_id:
            continue
        op_a = loc_defs[loc_id].ops.get(1, "")
        op_b = loc_defs[partner_id].ops.get(1, "")
        if op_a not in _TRANSITION_OPS and op_b not in _TRANSITION_OPS:
            continue
        if loc_id not in pairs:
            pairs[loc_id] = partner_id
            count += 1
        if partner_id not in pairs:
            pairs[partner_id] = loc_id
            count += 1

    logger.info(f"  name pairs: {count} entries")


def _build_consecutive_pairs(loc_defs, pairs):
    """Pair adjacent loc IDs with complementary ops.

    Two modes:
      1. UP ↔ DOWN (original: ladders, staircases)
      2. Open → Close/Climb-down at id+1 or id+2 (doors, trapdoors,
         cupboards, chests, gates). 3-char name-root check filters
         false positives from unrelated adjacent locs.
    """
    _CLOSE_OR_DOWN = {"Close", "Climb-down"}
    count = 0
    for loc_id, defn in sorted(loc_defs.items()):
        if loc_id in pairs:
            continue
        op1 = defn.ops.get(1, "")

        # Mode 1: UP ↔ DOWN (id+1 only)
        if op1 in UP_OPS or op1 in DOWN_OPS:
            partner = loc_defs.get(loc_id + 1)
            if partner is not None and (loc_id + 1) not in pairs:
                p_op = partner.ops.get(1, "")
                if ((op1 in UP_OPS and p_op in DOWN_OPS) or
                        (op1 in DOWN_OPS and p_op in UP_OPS)):
                    pairs[loc_id] = loc_id + 1
                    pairs[loc_id + 1] = loc_id
                    count += 2
                    continue

        # Mode 2: Open → Close/Climb-down (id+1 then id+2)
        if op1 == "Open":
            for offset in (1, 2):
                pid = loc_id + offset
                partner = loc_defs.get(pid)
                if partner is None or pid in pairs:
                    continue
                p_op1 = partner.ops.get(1, "")
                p_op2 = partner.ops.get(2, "")
                if p_op1 not in _CLOSE_OR_DOWN and p_op2 not in _CLOSE_OR_DOWN:
                    continue
                # Name-root sanity: first 3 chars must match to avoid
                # pairing unrelated adjacent locs.
                n1 = defn.sym_name or ""
                n2 = partner.sym_name or ""
                if n1 and n2 and n1[:3] != n2[:3]:
                    continue
                pairs[loc_id] = pid
                pairs[pid] = loc_id
                count += 2
                break

    logger.info(f"  consecutive-ID pairs: {count} entries")


def _build_model_pairs(loc_defs, pairs):
    """Match unpaired Open locs to Close locs sharing the same models.

    Many gates reuse a shared model set across named variants:
    membergatel, barbariangatel, metalgateclosedl all share models
    model_1509,1 + model_1511,5 with metalgateopenl (op1=Close).
    OpenRune solves this with a server-side param (next_loc_stage);
    we solve it by matching the model fingerprint directly.

    Left/right is determined by name suffix (l/r, _l/_r, _left/_right)
    or the cache mirror field.
    """
    # Build model fingerprint index: frozenset(models) → [loc_ids]
    fp_index = {}
    for loc_id, defn in loc_defs.items():
        models = defn.raw.get("_models")
        if models:
            fp = frozenset(models)
            fp_index.setdefault(fp, []).append(loc_id)

    def _is_right(defn):
        name = defn.sym_name or ""
        return (name.endswith("r") or name.endswith("_r") or
                "_right" in name or defn.raw.get("mirror") == "yes")

    count = 0
    for loc_id, defn in loc_defs.items():
        if loc_id in pairs:
            continue
        if defn.ops.get(1) != "Open":
            continue
        models = defn.raw.get("_models")
        if not models:
            continue
        siblings = fp_index.get(frozenset(models), [])
        if len(siblings) < 2:
            continue

        right = _is_right(defn)

        # Find best Close variant: same L/R sense, lowest ID
        best = None
        for sid in siblings:
            if sid == loc_id:
                continue
            sdefn = loc_defs.get(sid)
            if not sdefn:
                continue
            if sdefn.ops.get(1) != "Close":
                continue
            if _is_right(sdefn) == right:
                if best is None or sid < best:
                    best = sid

        if best is not None:
            pairs[loc_id] = best
            pairs[best] = loc_id
            count += 2

    logger.info(f"  model-matched pairs: {count} entries")


def _build_trapdoor_ladder_pairs(loc_defs, pairs, resolved_to_base=None):
    """Connect open trapdoors to their underground ladders.

    Fixes a gap in consecutive-ID pairing: when the cache has
    closed(Open) → open(Climb-down+Close) → ladder(Climb-up) at
    consecutive IDs, the Open↔Close pair claims the open trapdoor
    first.  Its Climb-down never gets connected to the ladder.

    This pass overwrites the open→closed reverse entry with
    open→ladder.  The door pair is preserved through the
    closed→open direction (that's the side the door bucket needs).

    For the reverse pair (ladder→trapdoor), if the open trapdoor is
    a multiloc-resolved variant (not physically placed), the pair
    points to the multiloc base instead so find_partner_pos can
    locate it in loc_angles.
    """
    if resolved_to_base is None:
        resolved_to_base = {}
    count = 0
    for lid, defn in loc_defs.items():
        ops = defn.ops
        # Must have a climb-down type op on some slot...
        has_down = any(ops.get(n, "") in DOWN_OPS for n in (1, 2, 3))
        if not has_down:
            continue
        # ...AND a Close op (marks it as a togglable trapdoor)
        has_close = any(ops.get(n, "") == "Close" for n in (1, 2, 3))
        if not has_close:
            continue
        # Look for a climb-up partner at id+1 or id+2
        for offset in (1, 2):
            below = loc_defs.get(lid + offset)
            if below is None:
                continue
            if any(below.ops.get(n, "") in UP_OPS for n in (1, 2, 3)):
                # Forward: trapdoor → ladder (for Climb-down handler)
                pairs[lid] = lid + offset
                # Reverse: ladder → trapdoor surface position.
                # If the trapdoor is a multiloc variant, use the base
                # (that's what's physically placed in loc_angles).
                reverse_target = resolved_to_base.get(lid, lid)
                pairs[lid + offset] = reverse_target
                count += 1
                break

    logger.info(f"  trapdoor→ladder pairs: {count} entries")


# ── Classification ───────────────────────────────────────────────

def _classify_doors(loc_defs, pairs):
    """Extract {closed_id: open_id} door pairs from the raw dict.

    Direction determination ported unchanged from the old
    paired_transitions DOOR_PAIRS merge loop.  Most reliable: op text
    (closed door has op1=Open; open door has op1=Close/Climb-down).
    Falls back to name conventions.  The raw dict holds both
    directions of each pair, so the dict comprehension dedupes
    naturally — the hardcoded-entry skip happens at merge time in
    doors.py (this module doesn't import door_mechanics).
    """
    door_pairs = {}
    for loc_id, partner_id in pairs.items():
        defn_a = loc_defs.get(loc_id)
        defn_b = loc_defs.get(partner_id)
        if not defn_a or not defn_b:
            continue
        op_a = defn_a.ops.get(1, "")
        op_b = defn_b.ops.get(1, "")
        op_b2 = defn_b.ops.get(2, "")
        op_a2 = defn_a.ops.get(2, "")
        if (op_a == "Open" and
                (op_b in ("Close", "Climb-down") or
                 op_b2 in ("Close", "Climb-down"))):
            closed_id, open_id = loc_id, partner_id
        elif (op_b == "Open" and
                  (op_a in ("Close", "Climb-down") or
                   op_a2 in ("Close", "Climb-down"))):
            closed_id, open_id = partner_id, loc_id
        else:
            # Fallback: name-based direction
            sym_a = defn_a.sym_name or ""
            sym_b = defn_b.sym_name or ""
            if "_open" in sym_b and "_open" not in sym_a:
                closed_id, open_id = loc_id, partner_id
            elif "_open" in sym_a and "_open" not in sym_b:
                closed_id, open_id = partner_id, loc_id
            elif "_closed" in sym_a and "_closed" not in sym_b:
                closed_id, open_id = loc_id, partner_id
            elif "_closed" in sym_b and "_closed" not in sym_a:
                closed_id, open_id = partner_id, loc_id
            elif sym_b.startswith("open") and not sym_a.startswith("open"):
                closed_id, open_id = loc_id, partner_id
            elif sym_a.startswith("open") and not sym_b.startswith("open"):
                closed_id, open_id = partner_id, loc_id
            else:
                continue
        door_pairs.setdefault(closed_id, open_id)
    return door_pairs


# ── Public entry point ───────────────────────────────────────────

PairSets = namedtuple("PairSets",
                      ["door_pairs", "climb_pairs", "transition_pairs"])

_cache = None


def get_pairs(server):
    """Build (once) and return the classified pair sets.

    door_pairs:       {closed_id: open_id} — doors.py merges into
                      door_mechanics.DOOR_PAIRS
    climb_pairs:      {loc_id: partner_id} for locs with an UP/DOWN op
                      on slots 1-3 — ladders.py consults at handler
                      fire time for cross-area detection
    transition_pairs: {loc_id: partner_id} for locs with a
                      TRANSITION_ONLY_OPS op — transitions.py registers
                      keyed handlers

    A loc can appear in more than one bucket (e.g. an open trapdoor
    is in the climb bucket via Climb-down while its closed partner is
    a door-bucket key) — buckets serve different op slots, so overlap
    is correct, not a conflict.
    """
    global _cache
    if _cache is None:
        _cache = _build(server)
    return _cache


def _build(server):
    loc_defs = server.entity_defs.locs

    raw = {}
    _build_name_pairs(loc_defs, raw)
    _build_consecutive_pairs(loc_defs, raw)
    _build_model_pairs(loc_defs, raw)

    # Invert the multiloc table (base → variants) into resolved → base
    # for the trapdoor reverse-pair fix.  game_server populates
    # server.interactions._multiloc_table before plugin startup.
    multiloc_table = getattr(server.interactions, "_multiloc_table", {})
    if not multiloc_table:
        logger.warning(
            "loc_pairs: multiloc table empty at build time — "
            "trapdoor reverse pairs will target resolved variants "
            "(multiloc trapdoor climb-ups may fail partner lookup)")
    resolved_to_base = {}
    for base_id, (_vk, _vi, locs, _def) in multiloc_table.items():
        for _idx, rid in locs.items():
            resolved_to_base[rid] = base_id
        if _def is not None:
            resolved_to_base[_def] = base_id
    _build_trapdoor_ladder_pairs(loc_defs, raw, resolved_to_base)

    # Classify into buckets.
    door_pairs = _classify_doors(loc_defs, raw)
    climb_pairs = {}
    transition_pairs = {}
    for loc_id, partner_id in raw.items():
        defn = loc_defs.get(loc_id)
        if defn is None:
            continue
        for n in (1, 2, 3):
            op_text = defn.ops.get(n, "")
            if op_text in UP_OPS or op_text in DOWN_OPS:
                climb_pairs[loc_id] = partner_id
            elif op_text in TRANSITION_ONLY_OPS:
                transition_pairs[loc_id] = partner_id

    logger.info(
        f"LocPairs: {len(raw)} raw entries → "
        f"{len(door_pairs)} door, {len(climb_pairs)} climb, "
        f"{len(transition_pairs)} transition")
    return PairSets(door_pairs, climb_pairs, transition_pairs)


# ── Partner world-position lookup ────────────────────────────────

def find_partner_pos(loc_angles, partner_id, source_x, source_z,
                     map_loader):
    """Find the closest world placement of partner_id in loaded data.
    Falls back to force-loading dungeon-offset map squares."""
    best = _scan_closest(loc_angles, partner_id, source_x, source_z)
    if best is not None:
        return best

    # Partner not in loaded data — likely a dungeon transition.
    # Force-load the map square(s) at Z ± 6400 from the source.
    for dz in (_DUNGEON_Z_OFFSET, -_DUNGEON_Z_OFFSET):
        target_z = source_z + dz
        if 0 <= target_z <= 12800:
            map_loader.load_area(source_x, target_z, radius=16)

    return _scan_closest(loc_angles, partner_id, source_x, source_z)


def _scan_closest(loc_angles, partner_id, source_x, source_z):
    """Return (x, z, level) of the closest placement of partner_id,
    or None.  Distance = Manhattan on x,z (ignores level — partner
    is on a different floor by definition)."""
    best = None
    best_dist = float("inf")
    for (x, z, level, lid) in loc_angles:
        if lid != partner_id:
            continue
        dist = abs(x - source_x) + abs(z - source_z)
        if dist < best_dist:
            best = (x, z, level)
            best_dist = dist
    return best

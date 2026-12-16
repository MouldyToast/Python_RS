"""api/account/character/character_data.py — character save segments.

rsmod equivalent: CharacterDataStage.kt (Segment marker) +
CharacterStatData.kt (per-segment data classes).

Each Segment is one component of a character's saved state, parsed out
of the segment-shaped dict produced by Player.to_save_dict()
(api/player/player.py — the Group P contract). Segments are pure data;
CharacterApplier (character_applier.py) owns all mutation of the live
session — the rsmod Segment/Applier split.

parse_save_dict() is the single dict→segments boundary: it returns
only the segments present in the dict, so a partial or old save
applies what it has and leaves login defaults standing for the rest.

Units/caveats carried from the entity contract (do not re-derive):
  - stat rows: vis_level == base_level until stat boosts exist;
    fine_xp is OUR centi-xp (xp × 100), NOT rsmod's deci-xp — any
    conversion for shared rsmod tooling belongs in an applier, never
    in the stored rows.
  - worn rows restore into the fixed 14-slot inv-94 container.
  - varps stays a raw {varp_id: int} map here; the applier pushes it
    into the live PlayerVarps (never constructed from data classes).
  - saved_autocast values are stored as 2-lists (JSON); the applier
    restores the in-memory (autocast_id, defensive) tuples. Keys are
    plain strings (StaffVarBits.key: "staff"/"bladed_staff"/...) so
    JSON round-trips them unchanged.
"""

from dataclasses import dataclass, field

from api.account.character.character_data_stage import CharacterDataStage
from engine.game.inv import INV_INVENTORY, INV_SIZES, INV_WORN

# Container sizes live with the container (engine/game/inv.py
# INV_SIZES), sourced from dump.inv. Row validation below reads them.


@dataclass
class CharacterCoreData(CharacterDataStage.Segment):
    """Core character row: coords, hp, toggles — the rsmod `characters`
    table columns we carry (x, z, level, run mode, music mode).
    Every field optional (None = absent from the save; applier leaves
    the login default standing)."""
    spawn_x: object = None
    spawn_z: object = None
    spawn_level: object = None
    cur_x: object = None
    cur_z: object = None
    cur_level: object = None
    running: object = None
    hp: object = None
    max_hp: object = None          # persisted BASE hitpoints slot
    music_mode: object = None


@dataclass
class StatRow:
    """One stat row — rsmod CharacterStatData.Stat(type, vis, base, fineXp)."""
    stat: int
    vis_level: int
    base_level: int
    fine_xp: int                   # centi-xp (xp × 100) — see module doc


@dataclass
class CharacterStatData(CharacterDataStage.Segment):
    rows: list = field(default_factory=list)


@dataclass
class InvRow:
    """One stored item — rsmod inventory_objs row (slot, obj, count).
    [rsmod CharacterInventoryData.Obj]"""
    slot: int
    obj: int
    count: int
    meta: dict | None = None


@dataclass
class InvData:
    """One container's stored rows.
    [rsmod CharacterInventoryData.Inventory]"""
    inv_id: int
    rows: list = field(default_factory=list)   # [InvRow]


@dataclass
class CharacterInvsData(CharacterDataStage.Segment):
    """Every persisted container, in one segment.
    [rsmod CharacterInventoryData]

    Replaces the per-container CharacterWornData / CharacterInvData.
    A new container needs no new segment, no new applier and no new
    save key — it just appears in the list once it exists in
    session.invs with scope "perm".
    """
    invs: list = field(default_factory=list)   # [InvData]


@dataclass
class CharacterVarpData(CharacterDataStage.Segment):
    """Raw {varp_id: int} value map (rsmod: varps JSON TEXT column).
    Full-map for now — filtering to persistent-lifetime varps lands
    with the PlayerVarps lifetime notion (Sitting S-D)."""
    varps: dict = field(default_factory=dict)
    server_only: frozenset[int] = frozenset()


@dataclass
class CharacterAutocastData(CharacterDataStage.Segment):
    """saved_autocast selections + the varbit-backed defensive mode.
    Either field may be None independently (to_save_dict always emits
    _autocast_defensive; saved_autocast only once a staff was used)."""
    saved: object = None           # {str key: (autocast_id, defensive)} tuples
    defensive: object = None       # _autocast_defensive


@dataclass
class CharacterObjChargesData(CharacterDataStage.Segment):
    charges: dict = field(default_factory=dict)   # {varobj name: charges}


def parse_save_dict(d):
    """Segment-shaped save dict → list of present Segments.

    Accepts exactly the Player.to_save_dict() shape (Group P). Absent
    or None entries produce no segment. Order is the application
    order: core first (coords/hp), then containers, then varps last
    (varp pushes may depend on nothing, but keeping them last matches
    the login applier position right before the flush).
    """
    if d is None:
        return []
    segments = []

    core = CharacterCoreData(
        spawn_x=d.get("spawn_x"), spawn_z=d.get("spawn_z"),
        spawn_level=d.get("spawn_level"),
        cur_x=d.get("cur_x"), cur_z=d.get("cur_z"),
        cur_level=d.get("cur_level"),
        running=d.get("running"), hp=d.get("hp"), max_hp=d.get("max_hp"),
        music_mode=d.get("music_mode"),
    )
    if any(getattr(core, f) is not None for f in (
            "spawn_x", "spawn_z", "spawn_level", "cur_x", "cur_z",
            "cur_level", "running", "hp", "max_hp", "music_mode")):
        segments.append(core)

    if d.get("stats") is not None:
        segments.append(CharacterStatData(rows=[
            StatRow(stat=row["stat"], vis_level=row["vis_level"],
                    base_level=row["base_level"], fine_xp=row["fine_xp"])
            for row in d["stats"]
        ]))

    invs = parse_invs(d)
    if invs:
        segments.append(CharacterInvsData(invs=invs))

    if d.get("obj_charges") is not None:
        segments.append(CharacterObjChargesData(charges=dict(d["obj_charges"])))

    if d.get("saved_autocast") is not None or d.get("_autocast_defensive") is not None:
        saved = None
        if d.get("saved_autocast") is not None:
            saved = {k: tuple(v) for k, v in d["saved_autocast"].items()}
        segments.append(CharacterAutocastData(
            saved=saved, defensive=d.get("_autocast_defensive")))

    if d.get("varps") is not None:
        segments.append(CharacterVarpData(
            varps=dict(d["varps"]),
            server_only=frozenset(d.get("server_only_varps", ())),
        ))

    return segments

# Pre-migration saves carried one top-level key per container. The
# first save written after the invMap migration uses the generic
# "invs" list instead; this keeps those older files loading.
_LEGACY_INV_KEYS = (("debug_inv", INV_INVENTORY), ("worn", INV_WORN))


def _inv_rows(rows, inv_id):
    """[{slot, obj, count}] -> [InvRow], with the slot-range check the
    per-container parsers used to do. Unknown inv ids skip the check
    rather than guess a size."""
    size = INV_SIZES.get(inv_id)
    out = []
    for row in rows:
        slot = row["slot"]
        if size is not None and not 0 <= slot < size:
            raise ValueError(
                f"inv {inv_id} row slot {slot} outside container "
                f"(0..{size - 1})")
        out.append(InvRow(slot=slot, obj=row["obj"], count=row["count"], meta=row.get("meta")))
    return out


def parse_invs(d):
    """Save dict -> [InvData]. Prefers the generic "invs" list; falls
    back to the pre-migration per-container keys."""
    if d.get("invs") is not None:
        return [InvData(inv_id=entry["type"],
                        rows=_inv_rows(entry.get("objs", ()), entry["type"]))
                for entry in d["invs"]]
    out = []
    for key, inv_id in _LEGACY_INV_KEYS:
        if d.get(key) is not None:
            out.append(InvData(inv_id=inv_id,
                               rows=_inv_rows(d[key], inv_id)))
    return out

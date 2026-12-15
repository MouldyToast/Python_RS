"""Owned boat identity, saved locations and per-slot varps.

Health projection follows TSPS BoatVarbits.Sailing.js at 62775a1694d0.
"""

from dataclasses import asdict, dataclass, field
from typing import Literal

from api.config import refs
from api.sailing.boat_definitions import BOAT_TYPE_IDS
from api.sailing.boat_movement import ANGLE_UNITS
from api.sailing.dock_definitions import DOCK_BY_NAME, DOCK_LIST
from content.skills.sailing.sailing_defs import (
    BOAT_TYPES, VB_LAST_PERSONAL_BOAT,
    VB_BOARDED_BOAT_NAME_1, VB_BOARDED_BOAT_NAME_2, VB_BOARDED_BOAT_NAME_3,
)


# BoatVarbits.Sailing.js uses zero-based slots. Saved Python_RS slots are 1–5.
BOAT_SLOT_COUNT  = 5
BOAT_SLOT_BASE   = refs.varbits.sailing_boat_1_owned
BOAT_SLOT_STRIDE = 38

# Offsets within a slot (add to base + (slot-1)*stride)
_SLOT_OWNED              = 0
_SLOT_TYPE               = 1
_SLOT_PORT               = 2
_SLOT_BOTTLE_PREV_PORT   = 3
_SLOT_FACILITIES_UNALT   = 4
_SLOT_NAME_1             = 5
_SLOT_NAME_2             = 6
_SLOT_NAME_3             = 7
_SLOT_KEEL               = 8
_SLOT_HULL               = 9
_SLOT_SAIL               = 10
_SLOT_STEERING           = 11
_SLOT_FLAG               = 13
_SLOT_BRAZIER            = 14
_SLOT_TRIM               = 26
_SLOT_HOTSPOT_0          = 15


def sail_pattern_varbit(slot: int) -> int:
    """The five saved sail patterns use their own contiguous varbit family."""
    assert 1 <= slot <= BOAT_SLOT_COUNT
    return refs.varbits.sailing_boat_1_sail_pattern + slot - 1


def boat_slot_varbit(slot: int, offset: int) -> int:
    """Return the varbit ID for a given boat data slot (1–5) and offset."""
    assert 1 <= slot <= BOAT_SLOT_COUNT, f"boat slot {slot} out of range"
    return BOAT_SLOT_BASE + (slot - 1) * BOAT_SLOT_STRIDE + offset


_SLOT_HOTSPOT_11_BASE    = 20207
_SLOT_HOTSPOT_11_STRIDE  = 4


def hotspot_varbit(slot: int, hotspot: int) -> int:
    """Return the varbit ID for a facility hotspot (0–12) in a boat slot (1–5).
    Hotspots 0–10 sit at offset 15–25 within the slot stride.
    Hotspots 11–12 use a separate block (base 20207, stride 4)."""
    assert 1 <= slot <= BOAT_SLOT_COUNT
    assert 0 <= hotspot <= 12
    if hotspot <= 10:
        return boat_slot_varbit(slot, _SLOT_HOTSPOT_0 + hotspot)
    return _SLOT_HOTSPOT_11_BASE + (slot - 1) * _SLOT_HOTSPOT_11_STRIDE + (hotspot - 11)


@dataclass(frozen=True)
class BoatLocation:
    kind: Literal["docked", "at_sea"]
    dock: str
    pose: tuple[int, int, int] | None = None

    def docked_at(self, dock):
        return self.kind == "docked" and self.dock == dock.name


@dataclass(frozen=True)
class OwnedBoat:
    slot: int
    type: str
    location: BoatLocation


@dataclass
class SailingState:
    boats: dict[int, OwnedBoat] = field(default_factory=dict)
    active_boat_slot: int | None = None
    return_point: tuple[int, int, int] | None = None

    def record(self, slot, boat_type, location, *, activate=True):
        self.boats[slot] = OwnedBoat(slot, boat_type, location)
        if activate or self.active_boat_slot is None:
            self.active_boat_slot = slot

    def reconcile_owned_slots(self, session):
        """Ownership flags are authoritative once character varps are restored.

        Drop obsolete location records, not inventory or ownership data.
        Return any rejected active record so callers can recover the rider.
        """
        active = self.active_boat
        self.boats = {slot: boat for slot, boat in self.boats.items()
                      if owns_slot(session, slot)}
        if not owns_slot(session, self.active_boat_slot):
            self.active_boat_slot = None
            self.return_point = None
            return active
        return None

    @property
    def active_boat(self):
        return self.boats.get(self.active_boat_slot)

    def to_save(self):
        return asdict(self) if self.boats else None

    @classmethod
    def from_save(cls, session, data):
        if "boats" in data:
            boats = {}
            for entry in data["boats"].values():
                slot = int(entry["slot"])
                location = entry["location"]
                kind, dock = location["kind"], location["dock"]
                pose = location.get("pose")
                if (1 <= slot <= BOAT_SLOT_COUNT and entry["type"] in BOAT_TYPES
                        and dock in DOCK_BY_NAME and kind in ("docked", "at_sea")
                        and (pose is not None or kind == "docked")):
                    boats[slot] = OwnedBoat(
                        slot, entry["type"], BoatLocation(kind, dock, _read_pose(pose)),
                    )
            point = data.get("return_point")
            active = data.get("active_boat_slot")
            try:
                active = int(active) if active is not None else None
            except (ValueError, TypeError):
                active = None
            return cls(boats, active, tuple(point) if point else None)

        # Older saves kept docked poses per slot and the logout pose separately.
        state = cls(active_boat_slot=_legacy_active_slot(session))
        for slot, entry in data.get("docked_boats", {}).items():
            slot = int(slot)
            dock = DOCK_BY_NAME.get(entry["dock"])
            if dock is not None and owns_slot(session, slot):
                location = BoatLocation("docked", dock.name, _read_pose(entry.get("pose")))
                state.boats[slot] = OwnedBoat(slot, _legacy_boat_type(session, slot, dock), location)
        if data.get("aboard"):
            slot = int(data.get("data_slot", 1))
            dock = DOCK_BY_NAME.get(data.get("dock_name", "Port Sarim"), DOCK_LIST[0])
            pose = _read_pose((data.get("boat_fine_x", dock.boat_fine_x),
                               data.get("boat_fine_z", dock.boat_fine_z),
                               data.get("boat_angle", dock.angle)))
            state.record(slot, data.get("boat_type_key", "raft"), BoatLocation("at_sea", dock.name, pose))
            state.return_point = tuple(data.get("return_coords", dock.return_coords))
        return state


def _read_pose(pose):
    if pose is None:
        return None
    x, z, angle = map(int, pose)
    return x, z, angle & (ANGLE_UNITS - 1)


def get_sailing_state(session):
    state = getattr(session, "sailing_state", None)
    if state is None:
        state = session.sailing_state = SailingState()
    return state


def owns_slot(session, slot):
    return slot is not None and 1 <= slot <= BOAT_SLOT_COUNT and bool(
        session.varps.get_varbit(boat_slot_varbit(slot, _SLOT_OWNED))
    )


# Slot varps remain the sole saved source (TSPS 62775a1694d0,
# BoatVarbits.Sailing.js projects all three saved indices per owner slot).
_NAME_OFFSETS = (_SLOT_NAME_1, _SLOT_NAME_2, _SLOT_NAME_3)
_BOARDED_NAME_BITS = (VB_BOARDED_BOAT_NAME_1, VB_BOARDED_BOAT_NAME_2, VB_BOARDED_BOAT_NAME_3)


def saved_boat_name(varps, slot):
    return tuple(varps.get_varbit(boat_slot_varbit(slot, offset)) for offset in _NAME_OFFSETS)


def set_saved_boat_name(varps, slot, words):
    for offset, word in zip(_NAME_OFFSETS, words, strict=True):
        varps.set_varbit(boat_slot_varbit(slot, offset), word)


def sync_boarded_boat_name(varps, words, word_limits):
    """Project indices safely; never rewrite the source slot on display.

    Zero is a valid index sentinel selecting the packed default, not a
    request to initialize a name. Bounds come from the active cache.
    """
    for bit, word, limit in zip(_BOARDED_NAME_BITS, words, word_limits, strict=True):
        varps.set_varbit(bit, word if 0 <= word <= limit else 0)


def boat_hp_varbits(slot: int) -> tuple[int, int]:
    """The packed current and maximum HP varbits for a saved boat slot."""
    if not 1 <= slot <= BOAT_SLOT_COUNT:
        raise ValueError("invalid boat slot")
    return (refs.varbits.sailing_boat_1_stored_hp + slot - 1,
            refs.varbits.sailing_boat_1_stored_maxhp + slot - 1)


def current_boat_hp(varps, slot, fitted_max):
    hp_bit, max_hp_bit = boat_hp_varbits(slot)
    current = varps.get_varbit(hp_bit)
    previous_max = varps.get_varbit(max_hp_bit)
    if previous_max <= 0:
        # Old saves wrote current HP after repairs and left max HP unset.
        # An untouched slot starts at its fitted maximum.
        return min(current, fitted_max) if current > 0 else fitted_max
    damage = max(0, previous_max - current)
    return max(0, fitted_max - damage)


def store_boat_hp(varps, slot, current, fitted_max):
    if not 0 <= current <= fitted_max or fitted_max <= 0:
        raise ValueError("invalid boat health")
    hp_bit, max_hp_bit = boat_hp_varbits(slot)
    varps.set_varbit(hp_bit, current)
    varps.set_varbit(max_hp_bit, fitted_max)


def sync_boat_hp(varps, slot, fitted_max, *, new_boat=False):
    current = fitted_max if new_boat else current_boat_hp(varps, slot, fitted_max)
    store_boat_hp(varps, slot, current, fitted_max)
    return current


def _legacy_active_slot(session):
    slot = session.varps.get_varbit(VB_LAST_PERSONAL_BOAT)
    return slot if owns_slot(session, slot) else None


def previous_boat_slot(session):
    slot = get_sailing_state(session).active_boat_slot
    if slot is None:
        return _legacy_active_slot(session)
    return slot if owns_slot(session, slot) else None


def _legacy_boat_type(session, slot, dock):
    slot_type = session.varps.get_varbit(boat_slot_varbit(slot, _SLOT_TYPE))
    return next((key for key, type_id in BOAT_TYPE_IDS.items() if type_id == slot_type), dock.boat_type_key)


def boat_type_for_slot(session, slot, dock):
    boat = get_sailing_state(session).boats.get(slot)
    return BOAT_TYPES[boat.type if boat is not None else _legacy_boat_type(session, slot, dock)]

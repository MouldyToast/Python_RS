"""Door and gate state. Follows TSPS Doors.plugin.js at d0aa2a861628479b101aed64be1f8954cf89e5f0."""

import json
import re
from pathlib import Path
from typing import NamedTuple

from engine.game.loc_world import _send_synth_sound
from engine.game.movement import force_walk, telejump
from engine.game.player_queue import is_delayed
from engine.game.step_validator import can_travel

CATALOG = json.loads(Path(__file__).with_name("door_catalog.json").read_text(encoding="utf-8"))
DOOR_NAMES = frozenset(CATALOG["names"])
DOOR_NAME_PATTERN = re.compile(r"\b(?:doors?|doorway|gates?)\b", re.IGNORECASE)
OFFSETS = ((-1, 0), (0, 1), (1, 0), (0, -1))
LEFT_FACES = (3, 0, 1, 0)
RIGHT_FACES = (1, 2, 3, 2)
LEFT_OFFSETS = ((0, -1), (-1, 0), (0, 1), (-1, 0))
DIAGONAL_NORMALS = ((1, -1), (-1, -1), (-1, 1), (1, 1))
WOODEN_OFFSETS = (
    ((-1, 0), (-2, 0), 3),
    ((0, 1), (0, 2), 0),
    ((1, 0), (2, 0), 1),
    ((0, -1), (0, -2), 2),
)
WOODEN_CLOSE_OFFSETS = (
    ((0, -1), (1, -1), 1),
    ((-1, 0), (-1, -1), 2),
    ((0, 1), (-1, 1), 3),
    ((1, 0), (1, 1), 0),
)
WOODEN_PARTNER_OFFSETS = ((0, 1), (0, -1), (1, 0), (-1, 0),
                          (-1, -1), (-1, 1), (1, -1), (1, 1))

# Existing Python_RS mappings cover locs outside the TSPS catalog, including
# non-door Open/Close content that uses this same interaction path.
DOOR_PAIRS = {
    2827: 2828,     # shuttanothchest2 → opentanothchest1 (mismatched suffix number)
    3270: 3271,     # cavewitch_door → witchdoor (different name root)
    9563: 9564,     # prisonbarsdoor_locked → prisonbarsdoor_open (_locked not standard)
    11777: 11778,   # fai_varrock_door_taller → fai_varrock_poor_door_open (name mismatch)
    14752: 14753,   # wild_doubledoor_r → wild_doubledoor_open_l (r→open_l)
    134: 135,       # haunteddoorl → haunteddoorr (left/right, not open/close)
    883: 23918,     # rustic_fencegate_l → rustic_openfencegate_l (infix "open")
    # ── metal gates: closed → open (model_1509 + model_1511) ──
    # Hardcoded because the consecutive-ID matcher cross-wires L/R:
    # e.g. 1569 (metalgateclosedr, RIGHT) +2→ 1571 (metalgateopenl, LEFT)
    # passes the 3-char name-root check ("met"=="met") and poisons
    # DOOR_PAIRS_REVERSE[1571] with a RIGHT closed_id. The close handler
    # then fires closeRightDoor instead of closeLeftDoor → wrong position.
    # All 56 variants share the same open pair (1571 left / 1572 right).
    89: 1571, 94: 1571, 1568: 1571, 1600: 1571, 1727: 1571, 2039: 1571,
    2058: 1571, 2115: 1571, 2154: 1571, 2200: 1571, 2255: 1571, 2259: 1571,
    2391: 1571, 2432: 1571, 2673: 1571, 2814: 1571, 2865: 1571, 3506: 1571,
    6451: 1571, 9717: 1571, 9719: 1571, 11721: 1571, 23552: 1571, 37948: 1571,
    37953: 1571, 39657: 1571, 44050: 1571, 44052: 1571,
    90: 1572, 95: 1572, 1569: 1572, 1601: 1572, 1728: 1572, 2041: 1572,
    2060: 1572, 2116: 1572, 2155: 1572, 2199: 1572, 2256: 1572, 2260: 1572,
    2392: 1572, 2433: 1572, 2674: 1572, 2815: 1572, 2866: 1572, 3507: 1572,
    6452: 1572, 9718: 1572, 9720: 1572, 11722: 1572, 23554: 1572, 37952: 1572,
    37954: 1572, 39658: 1572, 44051: 1572, 44053: 1572,
}

DOUBLE_DOOR_LEFT_TO_RIGHT = {
    # ── metal gates (model_1509 + model_1511) ──
    # These swing in opposite directions (left +3, right +1) = double door,
    # NOT picket gate (+3 both). 8 moved from GATE table + 21 new.
    89: 90, 94: 95, 1568: 1569, 1600: 1601, 1727: 1728,
    2039: 2041, 2058: 2060, 2115: 2116, 2154: 2155, 2200: 2199,
    2255: 2256, 2259: 2260, 2391: 2392, 2432: 2433, 2673: 2674,
    2814: 2815, 2865: 2866, 3506: 3507, 6451: 6452,
    9717: 9718, 9719: 9720, 11721: 11722, 23552: 23554,
    26081: 26082,  # kr_camelot_metalgate (model_27467)
    37948: 37952, 37953: 37954, 39657: 39658,
    44050: 44051, 44052: 44053,
    # ── double doors ──
    777: 553, 1513: 1511, 1521: 1524, 1522: 1525, 1551: 1549, 1586: 1584, 1732: 1733,
    2011: 2012, 2048: 2049, 2102: 2104, 2416: 5667, 2546: 2548, 2624: 2625,
    3334: 3333, 3782: 3783, 3785: 3786, 4629: 4633, 4631: 4632, 4963: 4964,
    5453: 5454, 6238: 6240, 8738: 8739, 9038: 9039, 10262: 10264, 11621: 11620,
    12349: 12350, 13006: 13007, 13100: 13101, 14751: 14752, 17091: 17093,
    17911: 17912, 18415: 18414, 20698: 20679, 20838: 20837, 21507: 21505,
    22435: 22437, 24059: 24064, 24060: 24062, 24306: 24309, 24565: 24567,
    25526: 25527, 25595: 25594, 25638: 25640, 25708: 25710, 25748: 25750,
    25788: 25790, 25804: 25806, 25814: 25813, 25825: 25827, 26115: 26114,
    30387: 30388, 32404: 32405, 32406: 32407, 33572: 33570, 37937: 37938,
    37963: 37964, 39251: 39253, 42116: 42118, 42124: 42126, 48254: 48255,
    48258: 48259, 48266: 48267, 48724: 48725, 52594: 52597, 52604: 52607,
    53101: 53100, 56158: 56159, 56509: 56507, 56632: 56634, 60222: 60221,
    61336: 61337, 61338: 61339,
}
GATE_LEFT_TO_RIGHT = {
    # ── fence gates (model_966 + model_967 + model_968) ──
    166: 167, 883: 23917, 1558: 1560, 1730: 1731, 2261: 2262, 2438: 2439,
    3725: 3726, 4311: 4312, 8810: 8811, 9470: 9708, 30165: 30166, 44920: 44921,
    # ── rustic gates (model_7371) ──
    1561: 1562, 12816: 12817, 12986: 12987, 20847: 20848,
    # ── other gate families (non-metal, kept from original table) ──
    12045: 12047, 12723: 12725, 15510: 15512, 15514: 15516,
    20046: 20045, 21403: 21405, 24560: 24561,
    29487: 29486, 29489: 29488, 31954: 31953,
    44036: 44038, 44042: 44043,
}

class Loc(NamedTuple):
    id: int
    x: int
    z: int
    level: int
    shape: int
    angle: int

    def moved(self, loc_id, offset, angle):
        dx, dz = offset
        return Loc(loc_id, self.x + dx, self.z + dz, self.level, self.shape, angle)


class OpenDoor(NamedTuple):
    closed: tuple[Loc, ...]
    opened: tuple[Loc, ...]
    closed_id: int
    wooden: bool


def _wall_loc(entry):
    loc_id, x, z, level, angle, *shape = entry
    return Loc(loc_id, x, z, level, shape[0] if shape else 0, angle)


VARROCK_GATE = CATALOG["varrockGate"]
VARROCK_CLOSED = tuple(map(_wall_loc, VARROCK_GATE["closed"]))
VARROCK_OPEN = tuple(map(_wall_loc, VARROCK_GATE["opened"]))


class DoorMechanics:
    def __init__(self, world, defs, legacy_pairs, bus, *, play_area_sound):
        self.world = world
        self.defs = defs
        self.bus = bus
        self.play_area_sound = play_area_sound
        self.open_doors = {}
        self.closed_to_open = dict(CATALOG["closedToOpen"])
        self.open_to_closed = dict(CATALOG["openToClosed"])
        for pairs in (DOOR_PAIRS, legacy_pairs):
            for closed_id, open_id in pairs.items():
                if closed_id not in self.closed_to_open and closed_id not in self.open_to_closed:
                    self.closed_to_open[closed_id] = open_id
                    self.open_to_closed.setdefault(open_id, closed_id)
        self.open_in_place = set(CATALOG["inPlace"])
        self.open_on_own_tile = set(CATALOG["ownTile"])
        self.excluded = set(CATALOG["excluded"])
        self.double_families = dict(CATALOG["doubleFamilies"])
        self.double_partners = dict(CATALOG["doublePartners"])
        self.same_wall = set(CATALOG["sameWall"])
        self.double_open_ids = dict(CATALOG["doubleOpenIds"])
        self.double_open_roles = dict(CATALOG["doubleOpenRoles"])
        self.wooden_gates = {}
        for gate in CATALOG["wooden"]:
            for leaf in gate:
                self.wooden_gates.setdefault(leaf, gate)
        self.composite = dict(CATALOG["composite"])
        self.sounds = dict(CATALOG["sounds"])
        self.locked = {loc_id for entry in CATALOG["locked"] for loc_id in entry["ids"]}
        self.legacy_doubles = {
            leaf: partner for left, right in DOUBLE_DOOR_LEFT_TO_RIGHT.items()
            for leaf, partner in ((left, right), (right, left))
        }
        self.legacy_gates = {
            leaf: (left, right) for left, right in GATE_LEFT_TO_RIGHT.items() for leaf in (left, right)
        }

    def _live_loc(self, loc_id, x, z, level):
        shape, angle = self.world.live_loc_is(x, z, level, loc_id)
        return Loc(loc_id, x, z, level, shape, angle) if shape is not None else None

    def _swap(self, outgoing, incoming):
        for loc in outgoing:
            self.world.remove_loc(loc.x, loc.z, loc.level, loc.id, loc.shape, loc.angle)
        for loc in incoming:
            self.world.place_loc(loc.x, loc.z, loc.level, loc.id, loc.shape, loc.angle)

    def _remember(self, closed, opened, closed_id, *, ticks=None, pass_through=False, wooden=False):
        state = OpenDoor(tuple(closed), tuple(opened), closed_id, wooden)
        for loc in state.opened:
            self.open_doors[loc] = state

        def revert(viewers):
            if self._restore(state) and not pass_through:
                sample = state.closed[0]
                sound = self._default_sound(closed_id, False)
                self.world.play_loc_sound(sample.x, sample.z, sample.level, sound, viewers)

        self.world.schedule_revert(state.closed, revert, ticks)

    def _restore(self, state):
        self.world.cancel_revert(state.closed)
        for loc in state.opened:
            if self.open_doors.get(loc) is state:
                self.open_doors.pop(loc)
        if any(self._live_loc(loc.id, loc.x, loc.z, loc.level) != loc for loc in state.opened):
            return False
        self._swap(state.opened, state.closed)
        return True

    def _default_sound(self, loc_id, opening):
        name = self.defs[loc_id].name if loc_id in self.defs else ""
        if name == "Gate" or (name not in DOOR_NAMES and loc_id in self.legacy_gates):
            return 67 if opening else 66
        return 62 if opening else 60

    def _play_click(self, clicked, session, closed_id, opening):
        open_sound, close_sound, radius = self.sounds.get(closed_id, (None, None, None))
        sound = (open_sound if opening else close_sound) or self._default_sound(closed_id, opening)
        if radius is not None:
            self.play_area_sound(clicked, sound, radius)
        else:
            _send_synth_sound(session, sound)

    def route(self, session, target, route):
        loc_id = target["id"]
        definition = self.defs.get(loc_id)
        name = definition.name if definition else ""
        if loc_id in self.locked or (name not in DOOR_NAMES and not DOOR_NAME_PATTERN.search(name)):
            return
        if route.shape == 9:
            target["door_approach"] = (session.cur_x, session.cur_z)
        if route.shape != 0:
            return
        ops = {op.lower() for op in definition.ops.values()}
        physical = Loc(target.get("base_id", loc_id), target["x"], target["z"],
                       session.cur_level, route.shape, route.angle)
        if physical not in VARROCK_OPEN and not ("close" in ops and "open" not in ops):
            route.block_access_flags |= 0x5

    def operate(self, session, dispatcher, target, option):
        visible_id = target["id"]
        base_id = target.get("base_id", visible_id)
        clicked = self._live_loc(base_id, target["x"], target["z"], session.cur_level)
        if clicked is None or base_id in self.excluded or visible_id in self.excluded:
            return False
        request = dict(session=session, dispatcher=dispatcher, target=target,
                       loc=clicked, option=option, handled=False)
        self.bus.publish_unbound("door:toggle", request=request)
        if request["handled"]:
            return True

        active = self.open_doors.get(clicked)
        if clicked in VARROCK_CLOSED or clicked in VARROCK_OPEN[2:]:
            return self._cross_varrock(session, clicked, active)
        if active is not None:
            if clicked.shape == 9 and len(active.closed) == 1 and not self._clear_diagonal_leaf(
                    session, clicked, active.closed[0], False, target.get("door_approach")):
                return True
            if self._restore(active):
                if active.wooden:
                    self.play_area_sound(active.closed[0], self._default_sound(active.closed_id, False), 0)
                else:
                    self._play_click(clicked, session, active.closed_id, False)
                return True
            return False

        wooden = None
        if visible_id in self.composite:
            opened = tuple(clicked.moved(loc_id, (dx, dz), angle)
                           for loc_id, dx, dz, angle in self.composite[visible_id])
            closed = (clicked,)
        elif (wooden := self._wooden_gate(clicked, visible_id)) is not None:
            closed, opened, opening = wooden
            if not opening:
                self._swap(closed, opened)
                self._play_click(clicked, session, opened[0].id, False)
                return True
        elif option != "close" and (double := self._double_door(clicked, visible_id)) is not None:
            closed, opened = double
        elif option != "close" and (picket := self._legacy_picket(clicked, visible_id)) is not None:
            closed, opened = picket
        else:
            return self._mapped_door(session, clicked, visible_id, option, target.get("door_approach"))

        self._swap(closed, opened)
        sound_id = visible_id if len(closed) == 1 else closed[0].id
        if len(closed) > 1 and closed[0].id not in self.sounds and closed[1].id in self.sounds:
            sound_id = closed[1].id
        self._remember(closed, opened, sound_id, wooden=wooden is not None)
        self._play_click(clicked, session, sound_id, True)
        return True

    def _cross_varrock(self, session, clicked, active):
        if is_delayed(session) or getattr(session, "force_walk_only", False):
            return True
        if active is None:
            if any(self._live_loc(loc.id, loc.x, loc.z, loc.level) != loc for loc in VARROCK_CLOSED):
                return False
            self._swap(VARROCK_CLOSED, VARROCK_OPEN)
            self._remember(VARROCK_CLOSED, VARROCK_OPEN, VARROCK_CLOSED[0].id,
                           ticks=VARROCK_GATE["closeTicks"], pass_through=True)
        line = VARROCK_GATE["crossX"]
        force_walk(session, line if session.cur_x < line else line - 1, clicked.z)
        return True

    def _partner(self, clicked, candidates, offsets, *, same_wall=False):
        for dx, dz in offsets:
            for loc_id in candidates:
                partner = self._live_loc(loc_id, clicked.x + dx, clicked.z + dz, clicked.level)
                if partner is not None and (not same_wall or
                        (partner.shape, partner.angle) == (clicked.shape, clicked.angle)):
                    return partner
        return None

    def _wooden_gate(self, clicked, visible_id):
        gate = self.wooden_gates.get(visible_id)
        if gate is None:
            return None
        opening = visible_id in gate[:2]
        old_hinge, old_extension = gate[:2] if opening else gate[2:]
        hinge_id, extension_id = gate[2:] if opening else gate[:2]
        from_hinge = visible_id == old_hinge
        partner = self._partner(clicked, (old_extension if from_hinge else old_hinge,), WOODEN_PARTNER_OFFSETS)
        if partner is None:
            return None
        hinge, extension = (clicked, partner) if from_hinge else (partner, clicked)
        offsets = WOODEN_OFFSETS if opening else WOODEN_CLOSE_OFFSETS
        hinge_offset, extension_offset, face = offsets[hinge.angle]
        opened_hinge = hinge.moved(hinge_id, hinge_offset, face)
        opened_extension = hinge.moved(extension_id, extension_offset, face)._replace(shape=extension.shape)
        return (hinge, extension), (opened_hinge, opened_extension), opening

    def _double_door(self, clicked, visible_id):
        family = self.double_families.get(visible_id)
        candidates = self.double_partners.get(visible_id)
        if family and not candidates:
            dx, dz = LEFT_OFFSETS[clicked.angle]
            delta = 3 if clicked.angle == 3 else -3
            partner = self._partner(clicked, (visible_id + delta,), ((dx, dz),))
            if partner is None:
                partner = self._partner(clicked, (visible_id - delta,), ((-dx, -dz),))
        else:
            legacy = self.legacy_doubles.get(visible_id)
            partner = self._partner(clicked, candidates or ((legacy,) if legacy else ()),
                                    OFFSETS, same_wall=visible_id in self.same_wall or not family)
        if partner is None:
            return None
        dx, dz = LEFT_OFFSETS[clicked.angle]
        partner_on_left = (partner.x - clicked.x, partner.z - clicked.z) == (dx, dz)
        left, right = (partner, clicked) if partner_on_left else (clicked, partner)
        role_ids = self.double_open_roles.get(visible_id)
        opened = []
        for leaf, faces in ((left, LEFT_FACES), (right, RIGHT_FACES)):
            closed_id = visible_id if leaf == clicked else leaf.id
            if role_ids:
                open_id = role_ids[0 if leaf == clicked else 1]
            elif family:
                open_id = self.double_open_ids.get(closed_id, closed_id + 1)
            else:
                open_id = self.closed_to_open.get(closed_id)
                if open_id is None:
                    return None
            offset = (0, 0) if closed_id in self.open_on_own_tile else OFFSETS[leaf.angle]
            opened.append(leaf.moved(open_id, offset, faces[leaf.angle]))
        return (left, right), tuple(opened)

    def _legacy_picket(self, clicked, visible_id):
        pair = self.legacy_gates.get(visible_id)
        if pair is None or visible_id in self.wooden_gates:
            return None
        left_id, right_id = pair
        from_left = visible_id == left_id
        dx, dz = OFFSETS[(clicked.angle + (1 if from_left else 3)) & 3]
        partner = self._partner(clicked, (right_id if from_left else left_id,), ((dx, dz),), same_wall=True)
        left_open, right_open = map(self.closed_to_open.get, pair)
        if partner is None or left_open is None or right_open is None:
            return None
        left, right = (clicked, partner) if from_left else (partner, clicked)
        hinge_offset, extension_offset, angle = WOODEN_OFFSETS[left.angle]
        return (left, right), (left.moved(left_open, hinge_offset, angle),
                               left.moved(right_open, extension_offset, angle))

    def _mapped_door(self, session, clicked, visible_id, option, approach):
        opening = option != "close" and visible_id in self.closed_to_open
        closed_id = visible_id if opening else self.open_to_closed.get(visible_id)
        if closed_id is None or (option != "close" and visible_id == closed_id and not opening):
            return False
        next_id = self.closed_to_open[closed_id] if opening else closed_id
        in_place = closed_id in self.open_in_place
        definition = self.defs.get(closed_id)
        own_tile = (in_place or closed_id in self.open_on_own_tile
                    or (definition is not None and definition.sym_name.endswith("_reverse")))
        offset_angle = (clicked.angle + (clicked.shape == 9) + (not opening)) & 3
        offset = OFFSETS[offset_angle] if clicked.shape in (0, 9) and not own_tile else (0, 0)
        angle = clicked.angle if in_place else (clicked.angle + (1 if opening else -1)) & 3
        next_loc = clicked.moved(next_id, offset, angle)
        if clicked.shape == 9 and not self._clear_diagonal_leaf(session, clicked, next_loc, opening, approach):
            return True
        self._swap((clicked,), (next_loc,))
        if opening:
            self._remember((clicked,), (next_loc,), closed_id)
        self._play_click(clicked, session, closed_id, opening)
        return True

    def _clear_diagonal_leaf(self, session, clicked, next_loc, opening, approach):
        if (session.cur_x, session.cur_z) != (next_loc.x, next_loc.z):
            return True
        origin = clicked if opening else next_loc
        nx, nz = DIAGONAL_NORMALS[origin.angle]
        dx, dz = OFFSETS[clicked.angle] if opening else (nx, nz)
        def side(x, z):
            return (x - origin.x) * nx + (z - origin.z) * nz
        value = side(*(approach or (session.cur_x, session.cur_z))) or side(session.cur_x, session.cur_z) or 1
        sign = 1 if value > 0 else -1
        turn = -1 if sign * (dx * nx + dz * nz) < 0 else 1
        for dx, dz in ((dx * turn, dz * turn), (nx * sign, 0), (0, nz * sign)):
            x, z = next_loc.x + dx, next_loc.z + dz
            if side(x, z) * sign > 0 and can_travel(self.world.collision, clicked.level,
                                                   next_loc.x, next_loc.z, dx, dz):
                telejump(session, x, z)
                return True
        return False


def handle_door_open(session, dispatcher, target):
    handle_door_operation(session, dispatcher, target, "open")


def handle_door_close(session, dispatcher, target):
    handle_door_operation(session, dispatcher, target, "close")


def handle_door_operation(session, dispatcher, target, option):
    doors = getattr(dispatcher, "door_mechanics", None)
    if doors is None:
        dispatcher.send_message(session, "Nothing interesting happens.")
    elif not doors.operate(session, dispatcher, target, option):
        dispatcher.send_message(session, "The door doesn't budge.")

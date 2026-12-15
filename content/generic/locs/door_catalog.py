"""Build the packed loc catalog in the order used by TSPS Doors.plugin.js."""

import json
import re
from collections import defaultdict
from pathlib import Path


DOOR_DATA = json.loads(Path(__file__).with_name("door_catalog.json").read_text(encoding="utf-8"))
DOOR_NAMES = frozenset(DOOR_DATA["names"])
LEAF_SIDE_SUFFIXES = {("", "l"), ("", "r"), ("l", "r"), ("left", "right"), ("", "_mirr"), ("", "_mirror")}
MIRROR_NAME = re.compile(r"(.+)(_mirr(?:or)?)")
DOOR_END = re.compile(r"_((?:door|gate)\d*)$")


def _is_mirrored_leaf_name(a, b):
    if not a or not b or a == b:
        return False
    start = 0
    for left, right in zip(a, b):
        if left != right:
            break
        start += 1
    end = 0
    for left, right in zip(reversed(a[start:]), reversed(b[start:])):
        if left != right:
            break
        end += 1
    # "left_closed" and "right_closed" share the t before the suffix.
    return any(tuple(sorted((a[start:len(a) - n], b[start:len(b) - n]))) in LEAF_SIDE_SUFFIXES
               for n in range(end, -1, -1))


class DoorCatalog:
    def __init__(self, loc_types, symbol_ids, data=DOOR_DATA):
        self.closed_to_open = {}
        self.open_to_closed = {}
        self.own_tile = set(data["ownTile"])
        self.double_families = {loc_id: tuple(family)
                                for family in data["doubleFamilies"] for loc_id in family}
        partners = defaultdict(list)
        for left, right in data["doublePartners"]:
            partners[left].append(right)
            partners[right].append(left)
        self.double_partners = {loc_id: tuple(ids) for loc_id, ids in partners.items()}
        self.double_open_ids = dict(data["doubleOpenIds"])
        self.same_wall = set()

        self._build(loc_types, symbol_ids, data)

    def _register_double(self, left, right, left_open, right_open):
        family = tuple(dict.fromkeys((left, right, left_open, right_open)))
        for loc_id in family:
            self.double_families[loc_id] = family
            self.same_wall.add(loc_id)
        for loc_id, partner in ((left, right), (right, left), (left_open, right_open), (right_open, left_open)):
            self.double_partners[loc_id] = (partner,)
        self.double_open_ids[left] = left_open
        self.double_open_ids[right] = right_open

    def _build(self, loc_types, symbol_ids, data):
        names = {loc_id: name for name, loc_id in symbol_ids.items()}
        actions = {loc_id: frozenset(option.lower() for option in loc["ops"].values() if option)
                   for loc_id, loc in loc_types.items() if loc["ops"]}
        self_opening = set(data["selfOpening"])
        single_open = dict(data["singleOpen"])
        wooden_ids = {loc_id for gate in data["wooden"] for loc_id in gate}

        def is_open(loc_id):
            return "open" in actions.get(loc_id, ())

        def close_only(loc_id):
            options = actions.get(loc_id, ())
            return "close" in options and "open" not in options

        def open_only(loc_id):
            options = actions.get(loc_id, ())
            return "open" in options and "close" not in options

        def models(loc_id):
            return loc_types.get(loc_id, {}).get("models")

        def named_open(loc_id):
            name = names.get(loc_id)
            if not name:
                return None
            for candidate in (f"{name}_open", name.replace("closed", "open", 1),
                              DOOR_END.sub(r"_open_\1", name)):
                target = symbol_ids.get(candidate)
                if candidate != name and target is not None and models(target) == models(loc_id):
                    return target
            return None

        def is_named_mirrored_pair(left, right):
            a, b = loc_types.get(left), loc_types.get(right)
            return (a is not None and b is not None and a["name"] == b["name"]
                    and models(left) and models(left) == models(right)
                    and open_only(left) and open_only(right)
                    and _is_mirrored_leaf_name(names.get(left), names.get(right))
                    and named_open(left) is not None and named_open(right) is not None)

        forward, reverse = self.closed_to_open, self.open_to_closed
        double_ids = self.double_families
        consecutive_leaves = []
        for loc_id in sorted(loc_types):
            definition = loc_types[loc_id]
            name = definition["name"]
            if name not in DOOR_NAMES or not is_open(loc_id) or loc_id in wooden_ids:
                continue
            if loc_id in self_opening:
                forward[loc_id] = loc_id
                continue
            next_id = named_open(loc_id)
            if names.get(loc_id, "").endswith("_reverse"):
                self.own_tile.add(loc_id)
            if (next_id is not None and loc_types.get(next_id, {}).get("name") == name
                    and close_only(next_id) and loc_id not in double_ids and next_id not in double_ids
                    and not is_named_mirrored_pair(loc_id, loc_id + 1)
                    and not is_named_mirrored_pair(loc_id - 1, loc_id)):
                forward[loc_id] = next_id
                reverse[next_id] = loc_id
                continue

            neighbour = loc_id + 1
            if loc_types.get(neighbour, {}).get("name") != name:
                continue
            if "close" in actions.get(neighbour, ()):
                if not is_open(neighbour):
                    forward[loc_id] = neighbour
                    reverse[neighbour] = loc_id
                continue
            if (is_open(neighbour) and neighbour not in self_opening
                    and models(neighbour) == models(loc_id)
                    and loc_id not in double_ids and neighbour not in double_ids
                    and loc_id not in reverse and loc_id not in forward and neighbour not in forward):
                forward[loc_id] = loc_id
                forward[neighbour] = neighbour
                consecutive_leaves.append((loc_id, neighbour))

            inner, outer = loc_id + 2, loc_id + 3
            inner_matches = loc_types.get(inner, {}).get("name") == name and close_only(inner)
            if (not actions.get(neighbour) and inner_matches and models(inner) == models(loc_id)
                    and loc_id not in double_ids and inner not in double_ids
                    and loc_id not in reverse and loc_id not in forward):
                forward[loc_id] = inner
                reverse[inner] = loc_id
            if (loc_id not in forward and outer not in reverse and models(loc_id) and models(neighbour)
                    and open_only(neighbour) and inner_matches and models(inner) == models(neighbour)
                    and loc_types.get(outer, {}).get("name") == name and close_only(outer)
                    and models(outer) == models(loc_id)
                    and not any(p in double_ids for p in (loc_id, neighbour, inner, outer))):
                forward[loc_id] = outer
                reverse[outer] = loc_id

        for closed, opened in single_open.items():
            forward[closed] = opened
            # Live open state retains the original loc even when the open ID is shared.
            reverse.setdefault(opened, closed)

        for left, right in consecutive_leaves:
            if left in single_open or right in single_open:
                continue
            left_open, right_open = named_open(left), named_open(right)
            if left_open is None or right_open is None:
                left_open, right_open = left, right
            self._register_double(left, right, left_open, right_open)

        mirror_families = []
        for right, name in names.items():
            match = MIRROR_NAME.fullmatch(name)
            if not match:
                continue
            base, suffix = match.groups()
            left = symbol_ids.get(base)
            left_open = symbol_ids.get(f"{base}_open")
            right_open = symbol_ids.get(f"{base}_open{suffix}")
            if right_open is None:
                right_open = symbol_ids.get(f"{name}_open")
            family = (left, right, left_open, right_open)
            if any(loc_id is None or loc_id in double_ids or loc_id in single_open for loc_id in family):
                continue
            if (not all(loc_types.get(loc_id, {}).get("name") in DOOR_NAMES for loc_id in family)
                    or not all(open_only(loc_id) for loc_id in (left, right))
                    or not all(close_only(loc_id) for loc_id in (left_open, right_open))
                    or not models(left) or len({models(loc_id) for loc_id in family}) != 1):
                continue
            mirror_families.append(family)

        for left, right, left_open, right_open in mirror_families:
            forward[left], forward[right] = left_open, right_open
            reverse[left_open], reverse[right_open] = left, right
            self._register_double(left, right, left_open, right_open)

        # Adjacent Arceuus leaves can be different colours.
        for family in data["arceuus"]:
            self._register_double(*family)
        colours = tuple(loc_id for family in data["arceuus"] for loc_id in family)
        for left, right in ((0, 1), (1, 0), (2, 3), (3, 2)):
            for loc_id in colours[left::4]:
                self.double_partners[loc_id] = colours[right::4]
        for loc_id in colours:
            self.double_families[loc_id] = colours

        for left, left_open in forward.items():
            right = left + 2
            right_open = right + 1
            family = (left, right, left_open, right_open)
            if (left_open == left + 1 and forward.get(right) == right_open
                    and not any(loc_id in double_ids or loc_id in single_open for loc_id in family)
                    and _is_mirrored_leaf_name(names.get(left), names.get(right))):
                self._register_double(*family)

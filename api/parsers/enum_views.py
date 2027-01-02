"""Symbolic server views over ordered packed enum entries."""

from collections.abc import Mapping

from api.parsers.sym_resolve import read_spot_names, read_symbol_maps

# Enum tags are unsigned bytes, distinct from parameter type IDs.
_SYMBOLS = {
    "o": "obj", "O": "obj", "S": "stat", "v": "inv", "d": "graphic",
    "g": "enum", "J": "struct", "\xd0": "dbrow", "m": "model", "l": "loc",
    "`": "wma", "y": "category", "n": "npc", "f": "fontmetrics", "\xd8": "dbtable",
}


class EnumViews(Mapping):
    """Project only requested maps. Explicit server entries never include defaults."""

    def __init__(self, loader, definitions):
        self.definitions = definitions
        self._loader = loader
        self._ids = {"enum": loader.enum_ids, "inv": loader.inv_ids}
        if loader.dbrow_ids:
            self._ids["dbrow"] = loader.dbrow_ids
        if loader.struct_ids:
            self._ids["struct"] = loader.struct_ids
        self._views = {}

    def __iter__(self):
        return iter(self.definitions)

    def __len__(self):
        return len(self.definitions)

    def __getitem__(self, enum_id):
        if enum_id in self._views:
            return self._views[enum_id]
        definition = self.definitions[enum_id]
        result = {"values": {}, "str_values": {}}
        numeric = definition.key_type == ord("i")
        values = result["values" if numeric else "str_values"]
        for key, value in definition.entries:
            label = key if numeric else self._label(definition.key_type, key)
            values[label] = self._label(definition.value_type, value)
        self._views[enum_id] = result
        return result

    def _label(self, tag, value):
        kind = chr(tag)
        if kind in ("i", "s", "\xcf"):
            return str(value)
        if value == -1:
            return "null"
        if kind == "1":
            return {0: "false", 1: "true"}[value]
        if kind == "I":
            interface, child = divmod(value, 65536)
            if child == 65535:
                return self._loader.interface_ids[interface] + ":com_65535"
            return self._loader.component_names[interface, child]
        if kind == "c":
            plane, xz = divmod(value, 1 << 28)
            x, z = divmod(xz, 1 << 14)
            return f"{plane}_{x >> 6}_{z >> 6}_{x & 63}_{z & 63}"
        if kind in ("R", "C", "x"):
            prefix = {"R": "area", "C": "colour", "x": "texture"}[kind]
            return f"{prefix}_{value}"
        if kind == "t":
            if "spot" not in self._ids:
                _, self._ids["spot"] = read_spot_names(self._loader.path / "config/dump.spot")
            return self._ids["spot"][value]
        namespace = _SYMBOLS[kind]
        if namespace not in self._ids:
            _, ids = read_symbol_maps(self._loader.path, namespace + ".sym", required=True)
            self._ids[namespace] = ids
        return self._ids[namespace][value]

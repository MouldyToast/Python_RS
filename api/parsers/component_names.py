"""
component_names.py — Named component lookup (log formatting).

Loads the component.sym file from osrs-dumps to resolve
(interface_id, component_id) → "interface_name:component_name".

Handler registration lives in api/config/refs.py — ids are declared, not
traced. COMPONENT_EVENTS remains for the IF_SETEVENTS ranges whose
extents are only known at runtime (inventory and worn-slot counts,
emote grid size); the declared ranges are in refs._EVENT_TABLE and the
two are merged by refs.build_component_events().

Usage:
    from api.parsers.component_names import ComponentNames, COMPONENT_EVENTS

    names = ComponentNames("path/to/osrs-dumps/symbols/component.sym")
    print(names.get(116, 30))   # → "settings_side:runmode"
    print(names.get(160, 28))   # → "orbs:runbutton"
"""

import logging
from pathlib import Path

logger = logging.getLogger("rsprox.components")


class ComponentNames:
    """Lookup table: (interface_id, component_id) → name string.

    Loaded from osrs-dumps/symbols/component.sym.
    Format: "161:1\\ttoplevel_osrs_stretch:overlay_atmosphere"
    """

    def __init__(self, sym_path=None):
        self._names = {}  # {(iface, child): "name"}

        if sym_path is not None:
            self._load(Path(sym_path))

    def _load(self, path):
        if not path.exists():
            logger.warning(f"component.sym not found at {path}")
            return

        count = 0
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("//"):
                    continue
                parts = line.split("\t", 1)
                if len(parts) != 2:
                    continue
                key, name = parts
                if ":" not in key:
                    continue
                iface_str, child_str = key.split(":", 1)
                try:
                    iface = int(iface_str)
                    child = int(child_str)
                    self._names[(iface, child)] = name
                    count += 1
                except ValueError:
                    continue

        logger.info(f"ComponentNames: loaded {count} names")

    def get(self, interface_id, component_id, default=None):
        """Look up a component name. Returns 'iface_name:comp_name' or default."""
        return self._names.get((interface_id, component_id), default)

    def fmt(self, interface_id, component_id):
        """Format for logging: 'settings_side:runmode (116:30)' or just '116:30'."""
        name = self._names.get((interface_id, component_id))
        if name:
            return f"{name} ({interface_id}:{component_id})"
        return f"{interface_id}:{component_id}"


# IF_SETEVENTS ranges whose extents are only known at runtime — plugins
# register into this at startup (inventory/worn slot counts, emote grid,
# prayer filter menu). Fixed ranges are declared in refs._EVENT_TABLE.
# Format: {(iface, comp): (start_sub, end_sub, event_mask)}
# send_login_packets() merges both via refs.build_component_events().
COMPONENT_EVENTS = {}
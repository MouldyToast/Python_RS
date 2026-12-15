"""Content-owned revision 243 door and gate rules."""

import json
from pathlib import Path


DOOR_DATA = json.loads(Path(__file__).with_name("door_catalog.json").read_text(encoding="utf-8"))
DOOR_NAMES = frozenset(DOOR_DATA["names"])

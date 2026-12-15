"""TSPS NPC attributes used by enchanted-bolt effects."""

from functools import cache
import json
from pathlib import Path


BOLT_DEFENCES_PATH = Path(__file__).resolve().parents[2] / "data" / "definitions" / "tsps_npc_bolt_defences.json"


@cache
def npc_bolt_defences():
    with BOLT_DEFENCES_PATH.open(encoding="utf-8") as source:
        data = json.load(source)
    return {attribute: frozenset(ids) for attribute, ids in data["attributes"].items()}

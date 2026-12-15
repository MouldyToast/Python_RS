"""Revision-243 NPC toxin immunities from TSPS NpcDefinitionLoader."""

from functools import cache
import json
from pathlib import Path

NPC_STATUS_IMMUNITIES_PATH = Path(__file__).resolve().parents[2] / "data" / "definitions" / "tsps_npc_status_immunities.json"


@cache
def npc_toxin_immunities():
    with NPC_STATUS_IMMUNITIES_PATH.open(encoding="utf-8") as source:
        data = json.load(source)
    return frozenset(data["poison"]), frozenset(data["venom"])

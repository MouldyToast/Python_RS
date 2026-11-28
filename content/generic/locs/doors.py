"""
content/generic/locs/doors.py — door registration + pair merge. (v2)

OpenRune equivalent: content/generic/generic-locs/doors/
(DoorScript.kt, DoubleDoorScript.kt, PicketGate.kt).

v2 fixes and changes:

1. MERGE FIX (gates were dead): many closed gate variants share ONE
   open id — that is the entire point of the model-fingerprint trick
   (membergatel / barbariangatel / metalgateclosedl all open into
   metalgateopenl).  v1 skipped any pair whose open id was already in
   DOOR_PAIRS_REVERSE, which dropped every family member after the
   first — 288 of 931 pairs lost, including the Falador gate
   (1727/1728 → 1571/1572).  v2 skips on the CLOSED side only;
   hardcoded priority is preserved by the closed-key check and by
   setdefault on the reverse map (first mapping for an open id wins,
   hardcoded entries are there first).

2. REGISTRATION MOVED HOME: the generic Open/Close handlers register
   HERE now, not in settings_plugin — this module owns the door
   concern.  Registered on op slots 1-3: normal doors use op1, but
   open trapdoors carry Close on op2 (76 locs) or op3 (17 locs), and
   6 locs carry Open on op2.

Open/Close toggling path:
  on_op_loc_generic (ops 1-3, "open"/"close")
    → door_mechanics.handle_door_open / handle_door_close
      → DOOR_PAIRS / DOOR_PAIRS_REVERSE merged below.
        (mechanics extracted from loc_world in move #15)

Keyed handlers still beat generic text handlers in the dispatcher, so
boss/content plugins and climb registrations are unaffected.
"""

import logging

from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_op_loc_generic
from content.generic.locs.loc_pairs import get_pairs

logger = logging.getLogger("rsprox.content.doors")


class DoorPairScript(PluginScript):
    def startup(self, bus, server):
        from content.generic.locs import door_mechanics as _dm
        from content.generic.locs.door_mechanics import (
            handle_door_open, handle_door_close)

        # ── Generic Open/Close handlers (moved from settings_plugin)
        for _op in (1, 2, 3):
            on_op_loc_generic(bus, _op, "open",
                lambda session, dispatcher, info, **_:
                    handle_door_open(session, dispatcher, info))
            on_op_loc_generic(bus, _op, "close",
                lambda session, dispatcher, info, **_:
                    handle_door_close(session, dispatcher, info))

        # ── Merge discovered door pairs ──────────────────────────
        door_pairs = get_pairs(server).door_pairs
        merged = 0
        for closed_id, open_id in door_pairs.items():
            # Skip on the CLOSED side only: don't overwrite an
            # existing (hardcoded or earlier) mapping for this closed
            # id, and don't map a loc that's already someone's open
            # side.  The open id may legitimately repeat — many
            # closed variants share one open id (gate families), and
            # setdefault keeps the first/hardcoded reverse mapping.
            if (closed_id in _dm.DOOR_PAIRS
                    or closed_id in _dm.DOOR_PAIRS_REVERSE):
                continue
            _dm.DOOR_PAIRS[closed_id] = open_id
            _dm.DOOR_PAIRS_REVERSE.setdefault(open_id, closed_id)
            merged += 1

        logger.info(
            f"DoorPairScript: merged {merged} of {len(door_pairs)} "
            f"discovered door pairs into door_mechanics; generic "
            f"open/close registered on op slots 1-3")
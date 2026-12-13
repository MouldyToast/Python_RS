"""
content/transport/fairy_ring.py — Fairy Ring transport system.

Overworld fairy rings (loc 29495 fairyring_minorhub, loc 29560
fairyring_homehub).  POH fairy ring (loc 29228) is wired separately
in rooms/superior_garden.py — it calls open_configure() and
teleport_zanaris() from this module.

Implements:
  - 42 destinations with 3-letter codes
  - Dial interface (398) with 3 rotors + confirm
  - Travel log stub (381) — opens alongside dial, no favourites yet
  - Last-destination tracking via varbit 5374/20250
  - Zanaris direct teleport (op1)
  - Teleport sequence: flowers → vanish → appear → telejump

Varbit/varp architecture (cache-verified rev-239):
  fairyring_1  (3985) = bits 0-1 of varp 816 — rotor 1 (A=0 D=1 C=2 B=3)
  fairyring_2  (3986) = bits 2-3 of varp 816 — rotor 2 (I=0 L=1 K=2 J=3)
  fairyring_3  (3987) = bits 4-5 of varp 816 — rotor 3 (P=0 S=1 R=2 Q=3)
  fairyring_lastloc     (5374)  = bits 0-5 of varp 1423 — code index 0-63
  fairyring_lastloc_set (20250) = bit 6 of varp 1423 — has-last flag
  fairyring_lastloc_opvis (20251) = bits 0-6 — multiop visibility value

FX IDs (seq.sym / spotanim.sym verified):
  human_fairy_vanish  = 3265
  human_fairy_appear  = 3266
  fairy_flower_ring   = 569 (spotanim)
  sound 1098 on activation

Interface 398 — dial:
  Components 19-24 = rotor buttons (even=CCW, odd=CW per Java source)
  Component 26 = confirm/teleport button

Interface 381 — travel log (side panel):
  Component 6 = title text ("Travel log")

Reference: FairyRing.java, FairyRingObject.java,
           FairyRingCombination.java (Zenyte/Near Reality)
"""

import logging

from api.config import refs
from engine.events.event_bus import PluginScript
from engine.game.movement import telejump
from engine.game.player_queue import queue_action
from api.player_output.output import (
    _play_player_anim, _send_player_spotanim, _synth_sound,
)
from api.player_output.ui_api import (
    if_open_main_side_pair, if_set_text, close_modals, mes,
    run_client_script,
)
from api.script.script_dsl import on_op_loc, on_if_button_id

logger = logging.getLogger("rsprox.content.fairy_ring")

# ── Varbit IDs ────────────────────────────────────────────────
VARBIT_ROTOR_1 = refs.varbits.fairyring_1          # fairyring_1
VARBIT_ROTOR_2 = refs.varbits.fairyring_2          # fairyring_2
VARBIT_ROTOR_3 = refs.varbits.fairyring_3          # fairyring_3
VARBIT_LASTLOC = refs.varbits.fairyring_lastloc          # fairyring_lastloc (0-63)
VARBIT_LASTLOC_SET = refs.varbits.fairyring_lastloc_set     # fairyring_lastloc_set (0 or 1)

# ── Favourite slots ──────────────────────────────────────────
VARBIT_FAVE_OPVIS = refs.varbits.fairyrings_favourite_opvis      # fairyrings_favourite_opvis (varp 816 bits 6-17)
VARBIT_FAVE_BASE = refs.varbits.fairyring_fave_1       # fairyring_fave_1 … _10 (7-bit: 0-63 unset, 64+ set)
_FAVE_CODE_OFFSET = 64         # stored value = code_index + 64

# ── FX (seq.sym / spotanim.sym verified rev-239) ─────────────
ANIM_VANISH = 3265             # human_fairy_vanish
ANIM_APPEAR = 3266             # human_fairy_appear
SPOTANIM_FLOWERS = 569         # fairy_flower_ring
SOUND_ACTIVATE = 1098

# ── Loc IDs (loc.sym verified) ────────────────────────────────
LOC_MINORHUB = 29495           # fairyring_minorhub (world rings)
LOC_HOMEHUB = 29560            # fairyring_homehub  (Zanaris hub)

# ── Interface IDs ─────────────────────────────────────────────
IF_DIAL = refs.interfaces.fairyrings
IF_LOG = refs.interfaces.fairyrings_log
DIAL_CONFIRM_CHILD = 26        # confirm/teleport button on 398

# ── Rotor encoding ────────────────────────────────────────────
# Each rotor cycles through 4 letters.  The varbit value 0-3 maps
# to a letter in the cycle.  The dial buttons rotate CW or CCW.
#
# From FairyRingCombination.java CHARACTERS array:
#   rotor 0: A D C B  (vals 0 1 2 3)
#   rotor 1: I L K J
#   rotor 2: P S R Q
ROTOR_LETTERS = (
    ("A", "D", "C", "B"),      # rotor 0
    ("I", "L", "K", "J"),      # rotor 1
    ("P", "S", "R", "Q"),      # rotor 2
)

# Reverse lookup: (rotor_index, letter) → varbit value
_LETTER_TO_VAL = {}
for _row_idx, _row in enumerate(ROTOR_LETTERS):
    for _val, _ch in enumerate(_row):
        _LETTER_TO_VAL[(_row_idx, _ch)] = _val


def _code_to_vals(code):
    """Convert a 3-letter code like 'AIQ' → (rotor0_val, rotor1_val, rotor2_val)."""
    return (
        _LETTER_TO_VAL[(0, code[0])],
        _LETTER_TO_VAL[(1, code[1])],
        _LETTER_TO_VAL[(2, code[2])],
    )


def _code_to_index(code):
    """Convert a 3-letter code to the 0-63 index used by fairyring_lastloc.

    Index = row0 * 16 + row1 * 4 + row2
    where row0=ADCB→0123, row1=ILKJ→0123, row2=PSRQ→0123.

    Verified against dump.loc multiop3 table: AIP=64-64=0, AIS=65-64=1,
    AIR=66-64=2, AIQ=67-64=3, ALP=68-64=4, … BKS=121-64=57, …
    """
    v = _code_to_vals(code)
    return v[0] * 16 + v[1] * 4 + v[2]


def _index_to_code(index):
    """Convert a 0-63 index back to a 3-letter code."""
    r0 = (index >> 4) & 3
    r1 = (index >> 2) & 3
    r2 = index & 3
    return ROTOR_LETTERS[0][r0] + ROTOR_LETTERS[1][r1] + ROTOR_LETTERS[2][r2]


# ── Destination table ─────────────────────────────────────────
# (code, x, z, level, name, tag)
# name  = short label for dial confirm button
# tag   = region:description for the travel log
# Coordinates from FairyRing.java enum.  All level 0.
DESTINATIONS = (
    ("AIQ", 2996, 3114, 0, "Mudskipper Point", "Asgarnia: Mudskipper Point"),
    ("AIR", 2700, 3247, 0, "South-east of Ardougne", "Islands: South-east of Ardougne"),
    ("AJQ", 2735, 5221, 0, "Dorgesh-Kaan cave", "Dungeons: Dorgesh-Kaan cave"),
    ("AJR", 2780, 3613, 0, "Slayer cave near Rellekka", "Kandarin: Slayer cave near Rellekka"),
    ("AJS", 2500, 3896, 0, "Penguins near Miscellania", "Islands: Penguins"),
    ("AKQ", 2319, 3619, 0, "Piscatoris Hunter area", "Kandarin: Piscatoris Hunter area"),
    ("AKS", 2571, 2956, 0, "Feldip Hills Jungle Hunter", "Feldip Hills: Jungle Hunter area"),
    ("ALP", 2503, 3636, 0, "Lighthouse", "Islands: Lighthouse"),
    ("ALQ", 3597, 3495, 0, "Haunted Woods", "Morytania: Haunted Woods"),
    ("ALR", 3059, 4875, 0, "Abyss", "Other Realms: Abyss"),
    ("ALS", 2644, 3495, 0, "McGrubor's Wood", "Kandarin: McGrubor's Wood"),
    ("BIP", 3410, 3324, 0, "River Salve island", "Islands: River Salve"),
    ("BIQ", 3251, 3095, 0, "Kalphite Hive", "Kharidian Desert: Near the Kalphite Hive"),
    ("BIS", 2635, 3266, 0, "Ardougne Zoo", "Kandarin: Ardougne Zoo unicorns"),
    ("BJS", 2150, 3070, 0, "Zul-Andra", "Islands: Near Zul-Andra"),
    ("BJR", 2650, 4730, 0, "Fisher King Realm", "Realm of the Fisher King"),
    ("BKP", 2385, 3035, 0, "South of Castle Wars", "Feldip Hills: South of Castle Wars"),
    ("BKQ", 3041, 4532, 0, "Enchanted Valley", "Other Realms: Enchanted Valley"),
    ("BKR", 3469, 3431, 0, "Mort Myre Swamp", "Morytania: Mort Myre Swamp, south of Canifis"),
    ("BKS", 2412, 4434, 0, "Zanaris", "Other Realms: Zanaris"),
    ("BLP", 2437, 5126, 0, "TzHaar area", "Dungeons: TzHaar area"),
    ("BLR", 2740, 3351, 0, "Legends' Guild", "Kandarin: Legends' Guild"),
    ("CIP", 2513, 3884, 0, "Miscellania", "Islands: Miscellania"),
    ("CIQ", 2528, 3127, 0, "North-west of Yanille", "Kandarin: North-west of Yanille"),
    ("CIR", 1302, 3762, 0, "South of Mount Karuulm", "Kebos Lowlands: South of Mount Karuulm"),
    ("CIS", 1639, 3868, 0, "Arceuus House Library", "Zeah: Arceuus House Library"),
    ("CJR", 2705, 3576, 0, "Sinclair Mansion", "Kandarin: Sinclair Mansion"),
    ("CKP", 2075, 4848, 0, "Cosmic entity's plane", "Cosmic entity's plane"),
    ("CKR", 2801, 3003, 0, "Tai Bwo Wannai Village", "Karamja: Tai Bwo Wannai Village"),
    ("CKS", 3447, 3470, 0, "Canifis", "Morytania: Canifis"),
    ("CLP", 3082, 3206, 0, "South of Draynor Village", "Islands: South of Draynor Village"),
    ("CLR", 2740, 2738, 0, "Ape Atoll", "Islands: Ape Atoll"),
    ("CLS", 2682, 3081, 0, "Hazelmere's home", "Islands: Hazelmere's home"),
    ("DIR", 3038, 5348, 0, "Goraks' plane", "Other Realms: Goraks' plane"),
    ("DIS", 3108, 3149, 0, "Wizards' Tower", "Misthalin: Wizards' Tower"),
    ("DJP", 2658, 3230, 0, "Tower of Life", "Kandarin: Tower of Life"),
    ("DJR", 1455, 3658, 0, "Chasm of Fire", "Zeah: Chasm of Fire"),
    ("DKP", 2900, 3111, 0, "Karamja", "Karamja: Gnome Glider"),
    ("DKR", 3095, 3488, 0, "Edgeville", "Misthalin: Edgeville"),
    ("DKS", 2744, 3719, 0, "Polar Hunter area", "Kandarin: Polar Hunter area"),
    ("DLQ", 3423, 3016, 0, "North of Nardah", "Kharidian Desert: North of Nardah"),
    ("DLR", 2213, 3099, 0, "Poison Waste", "Islands: Poison Waste"),
)

# Fast lookup by code
_BY_CODE = {d[0]: d for d in DESTINATIONS}

# Zanaris destination
ZANARIS_CODE = "BKS"

# ── Component mapping for interface 381 ──────────────────────
# Alphabetical index: A=0 B=1 C=2 D=3, I=0 J=1 K=2 L=3, P=0 Q=1 R=2 S=3
# child = 12 + 2 * alpha_index  (text);  child+1 = star icon
_ALPHA = (
    {"A": 0, "B": 1, "C": 2, "D": 3},
    {"I": 0, "J": 1, "K": 2, "L": 3},
    {"P": 0, "Q": 1, "R": 2, "S": 3},
)

def _code_to_log_child(code):
    """3-letter code → 381 text component child (12-138 even)."""
    return 12 + 2 * (_ALPHA[0][code[0]] * 16
                     + _ALPHA[1][code[1]] * 4
                     + _ALPHA[2][code[2]])

# Reverse: log child → code (for IF_BUTTON handlers on 381:12-138 even)
_LOG_CHILD_TO_CODE = {}
for _d in DESTINATIONS:
    _LOG_CHILD_TO_CODE[_code_to_log_child(_d[0])] = _d[0]

# Fave components (381:141-150 text, 151-160 code, 161-165+167-171 icons)
_FAVE_TEXT_CHILDREN = tuple(range(141, 151))      # fave_1 … fave_10
_FAVE_CODE_CHILDREN = tuple(range(151, 161))      # fave_code_1 … _10
_FAVE_ICON_CHILDREN = (161, 162, 163, 164, 165,   # fave_icon_1 … _5
                       167, 168, 169, 170, 171)    # fave_icon_6 … _10
# icon child → slot index (0-9)
_FAVE_ICON_TO_SLOT = {c: i for i, c in enumerate(_FAVE_ICON_CHILDREN)}


# ══════════════════════════════════════════════════════════════
#  Teleport sequence
# ══════════════════════════════════════════════════════════════

def _do_teleport(session, dest):
    """Execute the fairy ring teleport with the full FX sequence.

    dest = (code, x, z, level, name) or None for invalid code.

    Sequence from FairyRing.java handle():
      tick 0: sound 1098 + spotanim 569 (flowers)
      tick 1: anim 3265 (vanish)
      tick 3: anim 3266 (appear) + telejump + close interfaces
      tick 5: clear anim (-1) — done

    The Java source has separate ticks 3 (appear anim) and 4 (telejump),
    but the appear anim plays AT the destination — rsmod's telejump is
    instant (same tick), so we telejump and play appear on the same
    queued tick.  The client sees: vanish at source → blank → appear
    at destination.
    """
    if dest is None:
        mes(session, "The fairy ring doesn't seem to respond "
            "to that combination.")
        return

    code, x, z, level, name = dest[0], dest[1], dest[2], dest[3], dest[4]

    # Close interfaces before the teleport sequence starts
    close_modals(session)

    # Tick 0: flowers + sound
    _synth_sound(session, SOUND_ACTIVATE)
    _send_player_spotanim(session, SPOTANIM_FLOWERS)

    # Tick 1: vanish anim
    def _t1(s):
        _play_player_anim(s, s.combat, ANIM_VANISH, 0)

    # Tick 3: telejump + appear anim + update last-destination
    def _t3(s):
        telejump(s, x, z, level)
        _play_player_anim(s, s.combat, ANIM_APPEAR, 0)
        # Persist last-used code
        idx = _code_to_index(code)
        s.varps.set_varbit(VARBIT_LASTLOC, idx)
        s.varps.set_varbit(VARBIT_LASTLOC_SET, 1)

    # Tick 5: clear sequence → idle stance
    def _t5(s):
        s.player_info_state.set_sequence(-1)

    queue_action(session, 1, _t1)
    queue_action(session, 3, _t3)
    queue_action(session, 5, _t5)


# ══════════════════════════════════════════════════════════════
#  Public API (for POH wiring / external callers)
# ══════════════════════════════════════════════════════════════

def teleport_zanaris(session):
    """Direct teleport to Zanaris (op1 on fairy rings)."""
    _do_teleport(session, _BY_CODE.get(ZANARIS_CODE))


def teleport_last_destination(session):
    """Teleport to the player's last-used fairy ring code."""
    has_last = session.varps.get_varbit(VARBIT_LASTLOC_SET)
    if not has_last:
        mes(session, "You haven't used the fairy ring "
            "teleportation system yet.")
        return
    idx = session.varps.get_varbit(VARBIT_LASTLOC)
    code = _index_to_code(idx)
    dest = _BY_CODE.get(code)
    _do_teleport(session, dest)


def teleport_to_code(session, code):
    """Teleport to a specific fairy ring code (for favourites / subops)."""
    dest = _BY_CODE.get(code)
    _do_teleport(session, dest)


# ══════════════════════════════════════════════════════════════
#  Travel log population
# ══════════════════════════════════════════════════════════════

def _populate_log(session):
    """Send IF_SETTEXT for all 42 destinations + all set favourites.

    MUST be called BEFORE if_open_main_side_pair — the CS2
    fairyrings_sort_init fires on 381 load and reads if_gettext()
    to decide visibility.  Text format: "<br>" + tag.
    """
    # Destination entries (381:12-138 even)
    for dest in DESTINATIONS:
        child = _code_to_log_child(dest[0])
        if_set_text(session, (IF_LOG, child), "<br>" + dest[5])

    # Favourite entries (381:141-150 text + 151-160 code)
    for slot in range(10):
        raw = session.varps.get_varbit(VARBIT_FAVE_BASE + slot)
        if raw >= _FAVE_CODE_OFFSET:
            code_index = raw - _FAVE_CODE_OFFSET
            code = _index_to_code(code_index)
            fave_dest = _BY_CODE.get(code)
            tag = fave_dest[5] if fave_dest else code
            if_set_text(session, (IF_LOG, _FAVE_TEXT_CHILDREN[slot]),
                        "<br>" + tag)
            if_set_text(session, (IF_LOG, _FAVE_CODE_CHILDREN[slot]),
                        code)
        else:
            if_set_text(session, (IF_LOG, _FAVE_TEXT_CHILDREN[slot]), "")
            if_set_text(session, (IF_LOG, _FAVE_CODE_CHILDREN[slot]), "")


# ══════════════════════════════════════════════════════════════
#  Dial refresh (from log / favourite clicks)
# ══════════════════════════════════════════════════════════════

def _refresh_dial(session, code):
    """Snap the dial rotors to a code and update the confirm button.

    Called when the player clicks 'Use code' on a travel log entry
    or favourite slot (FairyRingCombination.refresh in Java).
    """
    vals = _code_to_vals(code)
    session.varps.set_varbit(VARBIT_ROTOR_1, vals[0])
    session.varps.set_varbit(VARBIT_ROTOR_2, vals[1])
    session.varps.set_varbit(VARBIT_ROTOR_3, vals[2])
    session._fairy_ring_code = code
    _update_confirm_text(session, code)


# ══════════════════════════════════════════════════════════════
#  Favourite management
# ══════════════════════════════════════════════════════════════

def set_favourite(session, slot, code):
    """Set favourite slot (0-9) to a 3-letter code, or None to clear.

    Updates the varbit, refreshes the opvis bitmask, and re-sends
    the text on the log components so the CS2 picks up the change.
    """
    varbit_id = VARBIT_FAVE_BASE + slot
    if code is None:
        session.varps.set_varbit(varbit_id, 0)
        if_set_text(session, (IF_LOG, _FAVE_TEXT_CHILDREN[slot]), "")
        if_set_text(session, (IF_LOG, _FAVE_CODE_CHILDREN[slot]), "")
    else:
        idx = _code_to_index(code)
        session.varps.set_varbit(varbit_id, idx + _FAVE_CODE_OFFSET)
        dest = _BY_CODE.get(code)
        tag = dest[5] if dest else code
        if_set_text(session, (IF_LOG, _FAVE_TEXT_CHILDREN[slot]),
                    "<br>" + tag)
        if_set_text(session, (IF_LOG, _FAVE_CODE_CHILDREN[slot]),
                    code)
    _refresh_fave_opvis(session)


def _add_favourite(session, code):
    """Add a code to the first empty favourite slot."""
    for slot in range(10):
        raw = session.varps.get_varbit(VARBIT_FAVE_BASE + slot)
        if raw < _FAVE_CODE_OFFSET:
            set_favourite(session, slot, code)
            mes(session, "Added " + code + " to favourites.")
            return
    mes(session, "All favourite slots are full.")


def _remove_favourite(session, slot):
    """Remove the favourite at slot (0-9)."""
    set_favourite(session, slot, None)


def _refresh_fave_opvis(session):
    """Recompute fairyrings_favourite_opvis from all 10 slot varbits."""
    bits = 0
    for i in range(10):
        raw = session.varps.get_varbit(VARBIT_FAVE_BASE + i)
        if raw >= _FAVE_CODE_OFFSET:
            bits |= (1 << i)
    session.varps.set_varbit(VARBIT_FAVE_OPVIS, bits)


def _fave_slot_code(session, slot):
    """Read favourite slot (0-9) → code string, or None if empty."""
    raw = session.varps.get_varbit(VARBIT_FAVE_BASE + slot)
    if raw < _FAVE_CODE_OFFSET:
        return None
    return _index_to_code(raw - _FAVE_CODE_OFFSET)


def open_configure(session):
    """Open the fairy ring dial interface (398) + travel log (381).

    Resets the 3 rotor varbits to 0 (= A-I-P) so the dial starts
    in its default position, matching FairyRingCombination.open().

    Destination and favourite texts are sent BEFORE the interface
    opens because CS2 fairyrings_sort_init (8156) fires on 381 load
    and reads if_gettext() to decide visibility.
    """
    # Reset rotors to AIP
    session.varps.set_varbit(VARBIT_ROTOR_1, 0)
    session.varps.set_varbit(VARBIT_ROTOR_2, 0)
    session.varps.set_varbit(VARBIT_ROTOR_3, 0)
    session._fairy_ring_code = "AIP"

    # Populate travel log entries + favourites BEFORE opening.
    # The CS2 sort_init reads if_gettext on load; empty = hidden.
    _populate_log(session)

    # Open dial (main modal) + log (side modal)
    if_open_main_side_pair(session, IF_DIAL, IF_LOG)

    # Set the confirm button text to show current destination name
    _update_confirm_text(session, "AIP")

    # Set log title
    if_set_text(session, (IF_LOG, 6), "Travel log")

    # CS2 fairyrings_sort_init (8156) fires on 381 load and always
    # opens the search chatbox via meslayer_mode20 (mode 28).  Close
    # it immediately with meslayer_close (CS2 101), passing mode=28
    # so it only closes the fairy ring search layer.
    #
    # Do NOT use chatdefault_stopinput (CS2 4020) — it sets the varc
    # %snapshot_open=1 which persists.  On the second Configure open,
    # meslayer_mode20 sees snapshot_open=1 and calls if_close mid-load
    # → client NullPointerException.
    run_client_script(session, refs.client_scripts.meslayer_close, 28)


def _update_confirm_text(session, code):
    """Update the confirm button on the dial to show the destination name."""
    dest = _BY_CODE.get(code)
    text = dest[4] if dest else "Teleport to unknown location"
    if_set_text(session, (IF_DIAL, DIAL_CONFIRM_CHILD), text)


def _current_code(session):
    """Read the current dial code from the 3 rotor varbits."""
    v0 = session.varps.get_varbit(VARBIT_ROTOR_1)
    v1 = session.varps.get_varbit(VARBIT_ROTOR_2)
    v2 = session.varps.get_varbit(VARBIT_ROTOR_3)
    return ROTOR_LETTERS[0][v0] + ROTOR_LETTERS[1][v1] + ROTOR_LETTERS[2][v2]


# ══════════════════════════════════════════════════════════════
#  Dial interface button handlers (interface 398)
# ══════════════════════════════════════════════════════════════

def _handle_dial_button(session, component_child):
    """Handle a rotor button click on the dial interface.

    Components 19-24 map to 3 rotors × 2 directions:
      19 = rotor 0 CW   (odd  → +1)
      20 = rotor 0 CCW  (even → -1)
      21 = rotor 1 CW   (odd  → +1)
      22 = rotor 1 CCW  (even → -1)
      23 = rotor 2 CW   (odd  → +1)
      24 = rotor 2 CCW  (even → -1)

    From FairyRingCombination.java ingestion():
      index = (component - 19) / 2
      direction = ((component & 1) == 0) ? -1 : +1
    """
    rotor = (component_child - 19) // 2
    direction = 1 if (component_child & 1) == 1 else -1

    varbit = (VARBIT_ROTOR_1, VARBIT_ROTOR_2, VARBIT_ROTOR_3)[rotor]
    current = session.varps.get_varbit(varbit)
    new_val = (current + direction) % 4
    session.varps.set_varbit(varbit, new_val)

    # Update stored code and confirm text
    code = _current_code(session)
    session._fairy_ring_code = code
    _update_confirm_text(session, code)


def _handle_dial_confirm(session):
    """Handle the confirm/teleport button on the dial (component 26)."""
    code = getattr(session, "_fairy_ring_code", None)
    if code is None:
        code = _current_code(session)
    dest = _BY_CODE.get(code)
    _do_teleport(session, dest)


# ══════════════════════════════════════════════════════════════
#  Travel log click handlers (interface 381)
# ══════════════════════════════════════════════════════════════

def _handle_log_entry(session, child, op):
    """Destination text entry clicked (381:12-138 even)."""
    code = _LOG_CHILD_TO_CODE.get(child)
    if code is None:
        return
    if op == 1:       # Use code → snap dial
        _refresh_dial(session, code)
    elif op == 2:     # Add Favourite
        _add_favourite(session, code)


def _handle_log_star(session, child):
    """Destination star icon clicked (381:13-139 odd), op1=Add Favourite."""
    text_child = child - 1   # star is always text_child + 1
    code = _LOG_CHILD_TO_CODE.get(text_child)
    if code is None:
        return
    _add_favourite(session, code)


def _handle_fave_entry(session, slot, op):
    """Favourite text entry clicked (381:141-150)."""
    if op == 1:       # Use code → snap dial
        code = _fave_slot_code(session, slot)
        if code:
            _refresh_dial(session, code)
    elif op == 2:     # Remove Favourite
        _remove_favourite(session, slot)


def _handle_fave_icon(session, child):
    """Favourite star icon clicked (381:161-171), op1=Remove Favourite."""
    slot = _FAVE_ICON_TO_SLOT.get(child)
    if slot is not None:
        _remove_favourite(session, slot)


# ══════════════════════════════════════════════════════════════
#  Plugin registration
# ══════════════════════════════════════════════════════════════

class FairyRingScript(PluginScript):
    def startup(self, bus, server):
        # ── Loc handlers: world fairy rings ────────────────────
        # Handler kwargs from interaction_processor._publish:
        #   session=, tick=, interaction=, plus bus_kwargs
        for loc_id in (LOC_MINORHUB, LOC_HOMEHUB):
            # Op1 = Zanaris (direct teleport)
            on_op_loc(bus, 1, loc_id,
                      lambda session=None, **_:
                          teleport_zanaris(session))
            # Op2 = Configure (open dial)
            on_op_loc(bus, 2, loc_id,
                      lambda session=None, **_:
                          open_configure(session))
            # Op3 = Last-destination
            on_op_loc(bus, 3, loc_id,
                      lambda session=None, **_:
                          teleport_last_destination(session))

        # ── Dial interface (398) button handlers ───────────────
        # Handler kwargs from player_input_process._handle_if_button:
        #   session=, op=, sub=
        # Rotor buttons: components 19-24
        for child in range(19, 25):
            _c = child  # capture for closure
            on_if_button_id(
                bus, IF_DIAL, _c,
                lambda session=None, _child=_c, **_:
                    _handle_dial_button(session, _child))

        # Confirm button: component 26
        on_if_button_id(
            bus, IF_DIAL, DIAL_CONFIRM_CHILD,
            lambda session=None, **_:
                _handle_dial_confirm(session))

        # ── Travel log (381) handlers ─────────────────────────
        # Destination text entries (12-138 even): op1=Use code, op2=Add Favourite
        for _child in range(12, 139, 2):
            _c = _child
            on_if_button_id(
                bus, IF_LOG, _c,
                lambda session=None, op=None, _ch=_c, **_:
                    _handle_log_entry(session, _ch, op))

        # Destination star icons (13-139 odd): op1=Add Favourite
        for _child in range(13, 140, 2):
            _c = _child
            on_if_button_id(
                bus, IF_LOG, _c,
                lambda session=None, _ch=_c, **_:
                    _handle_log_star(session, _ch))

        # Favourite text entries (141-150): op1=Use code, op2=Remove
        for _slot in range(10):
            _s = _slot
            on_if_button_id(
                bus, IF_LOG, _FAVE_TEXT_CHILDREN[_s],
                lambda session=None, op=None, _sl=_s, **_:
                    _handle_fave_entry(session, _sl, op))

        # Favourite star icons (161-165, 167-171): op1=Remove
        for _child in _FAVE_ICON_CHILDREN:
            _c = _child
            on_if_button_id(
                bus, IF_LOG, _c,
                lambda session=None, _ch=_c, **_:
                    _handle_fave_icon(session, _ch))

        logger.info("Fairy ring system loaded — %d destinations, "
                    "10 favourite slots", len(DESTINATIONS))
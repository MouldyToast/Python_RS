"""
content/skills/firemaking/campfire_defs.py — Forester's Campfire tables.

PURE DATA. No logic, no engine imports. Same contract as
firemaking_defs.py / woodcutting_defs.py.

Ported from OpenRune-Server:
    content/skills/firemaking/CampfireEvents.kt     (handlers + data)
    or-cache/.../tables/skills/Firemaking.kt         (log table cols 7-9)
    or-cache/.../tables/skills/Firemaking.kt         (firelighters table)

Every sym was machine-checked against rev-239 osrs-dumps:
    6 loc syms (campfire variants)      → loc.sym ✓
    7 loc syms (convertible fires)      → loc.sym ✓
   11 seq syms (per-log tending anims)  → seq.sym ✓
    1 seq sym  (rest animation)         → seq.sym ✓
    5 spotanim syms (deferred)          → spotanim.sym ✓
   ─────────────────────────────────────────────────
   30 total                              zero misses
"""

from dataclasses import dataclass
from typing import Optional


# ── data class ───────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class CampfireLogData:
    """Campfire-specific data for one log type.

    sym:            obj.sym name — must match a LogType.sym in
                    firemaking_defs.LOGS for level/xp lookup.
    initial_ticks:  Duration when first creating a campfire.
    log_ticks:      Ticks added per log when tending.
    anim_sym:       seq.sym for tending animation, or None if the
                    log has no unique animation (coloured logs).
    """
    sym: str
    initial_ticks: int
    log_ticks: int
    anim_sym: Optional[str] = None


# ── campfire log table ───────────────────────────────────────────
# Data from OpenRune Firemaking.kt columns COL_FORESTER_INITIAL_TICKS,
# COL_FORESTER_LOG_TICKS, COL_FORESTER_ANIMATION.
# Sorted by level (matching firemaking_defs.LOGS order).
# raids_wood (kindling) excluded — not in OpenRune's campfire table.

CAMPFIRE_LOGS = [
    # ── standard logs ────────────────────────────────────────────
    CampfireLogData("logs",             initial_ticks=102, log_ticks=3,
                    anim_sym="forestry_campfire_burning_logs"),
    CampfireLogData("achey_tree_logs",  initial_ticks=102, log_ticks=3,
                    anim_sym="forestry_campfire_burning_achey_tree_logs"),
    CampfireLogData("oak_logs",         initial_ticks=109, log_ticks=10,
                    anim_sym="forestry_campfire_burning_oak_logs"),
    CampfireLogData("willow_logs",      initial_ticks=116, log_ticks=17,
                    anim_sym="forestry_campfire_burning_willow_logs"),
    CampfireLogData("teak_logs",        initial_ticks=118, log_ticks=19,
                    anim_sym="forestry_campfire_burning_teak_logs"),
    CampfireLogData("arctic_pine_log",  initial_ticks=121, log_ticks=22,
                    anim_sym="forestry_campfire_burning_arctic_pine_log"),
    CampfireLogData("maple_logs",       initial_ticks=123, log_ticks=24,
                    anim_sym="forestry_campfire_burning_maple_logs"),
    CampfireLogData("mahogany_logs",    initial_ticks=125, log_ticks=26,
                    anim_sym="forestry_campfire_burning_mahogany_logs"),
    CampfireLogData("yew_logs",         initial_ticks=130, log_ticks=31,
                    anim_sym="forestry_campfire_burning_yew_logs"),
    CampfireLogData("magic_logs",       initial_ticks=137, log_ticks=38,
                    anim_sym="forestry_campfire_burning_magic_logs"),
    CampfireLogData("redwood_logs",     initial_ticks=144, log_ticks=45,
                    anim_sym="forestry_campfire_burning_redwood_logs"),

    # ── coloured logs (no unique tending animation) ──────────────
    CampfireLogData("red_logs",           initial_ticks=102, log_ticks=3),
    CampfireLogData("green_logs",         initial_ticks=102, log_ticks=3),
    CampfireLogData("blue_logs",          initial_ticks=102, log_ticks=3),
    CampfireLogData("trail_logs_white",   initial_ticks=102, log_ticks=3),
    CampfireLogData("trail_logs_purple",  initial_ticks=102, log_ticks=3),
]


# ── campfire loc syms ────────────────────────────────────────────
# All verified against rev-239 loc.sym.

CAMPFIRE_LOCS = (
    "forestry_fire",          # 49927 — standard
    "forestry_fire_red",      # 49928
    "forestry_fire_green",    # 49929
    "forestry_fire_blue",     # 49930
    "forestry_fire_white",    # 49931
    "forestry_fire_purple",   # 49932
)


# ── convertible fires ───────────────────────────────────────────
# Fires that can be converted to campfires (use logs on fire).
# OpenRune basicFires = coloured fires + "loc.fire" (26185).
# Added roving_fire (5249) — it's the standard player-lit fire.

CONVERTIBLE_FIRES = (
    "roving_fire",            # 5249  — standard player-lit fire
    "fire",                   # 26185 — static world fire
    "red_fire",               # 26186
    "green_fire",             # 26575
    "blue_fire",              # 26576
    "trail_white_fire",       # 20000
    "trail_purple_fire",      # 20001
)


# ── fire → campfire mapping ─────────────────────────────────────
# Coloured fire → coloured campfire. All others default to
# forestry_fire (standard). From OpenRune firelighters() table.

FIRE_TO_CAMPFIRE = {
    "red_fire":           "forestry_fire_red",
    "green_fire":         "forestry_fire_green",
    "blue_fire":          "forestry_fire_blue",
    "trail_white_fire":   "forestry_fire_white",
    "trail_purple_fire":  "forestry_fire_purple",
}
CAMPFIRE_DEFAULT = "forestry_fire"


# ── constants ────────────────────────────────────────────────────

CAMPFIRE_MAX_TICKS = 300        # OpenRune: coerceIn(1, 300)
CAMPFIRE_TEND_INTERVAL = 9      # OpenRune weakQueue interval (ticks)
CAMPFIRE_MIN_DISTANCE = 5       # tiles between campfires
CAMPFIRE_LOC_SHAPE = 10         # same as fire — ground decor
CAMPFIRE_LOC_ROTATION = 1       # same as fire


# ── animations ───────────────────────────────────────────────────

REST_ANIM_SYM = "forestry_sitting_tea_loop"   # 10084


# ── Check (op2) status messages ──────────────────────────────────
# Thresholds from OpenRune CampfireEvents.showCampfireStatus().

STATUS_MESSAGES = (
    (58,  "The embers glow softly."),
    (118, "The flames flicker gently."),
    (178, "The fire burns steadily."),
    (238, "The fire burns brightly."),
    (999, "The roaring fire crackles invitingly."),
)


# ── messages ─────────────────────────────────────────────────────

MSG_NEARBY = ("There's a Forester's Campfire nearby, "
              "help tend to that one or move further away.")
MSG_NEED_TINDERBOX = "You need a Tinderbox to do this."
MSG_NO_LOGS = "You don't have any logs to add."


# ── smoke spotanims (deferred — MAP_ANIM not in zone queue) ──────
# forestry_campfire_smoke_01 = 2574  (angle 0)
# forestry_campfire_smoke_02 = 2575  (angle 90)
# forestry_campfire_smoke_03 = 2576  (angle 180)
# forestry_campfire_smoke_04 = 2577  (angle 270)
# forestry_campfire_burning_spotanim = 2582

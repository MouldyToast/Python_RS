"""
content/skills/firemaking/firemaking_defs.py — the Firemaking tables.

PURE DATA. No logic, no engine imports. Same contract as
woodcutting_defs.py / mining_defs.py: reviewable against the source
table without reading any code.

Ported from OpenRune-Server:
    content/skills/firemaking/Firemaking.java        (log table)
    content/skills/firemaking/FiremakingTool.java    (tool table)
    content/skills/firemaking/FiremakingAction.java  (constants)

Every sym was machine-checked against rev-239 osrs-dumps (obj.sym,
loc.sym, seq.sym): 43 syms, zero misses.

Sym traps caught during verification:
    arctic_pine_log          singular, NOT arctic_pine_logs
    raids_wood               OpenRune calls it "kindling"; sym is raids_wood
    trail_logs_white         NOT white_logs
    trail_logs_purple        NOT purple_logs
    daganoth_cave_magic_shortbow   seercull's obj sym
    aide_shortbow            training bow's obj sym

Fire LOC notes:
    All seven fire locs are scenery-only (no player-clickable ops in
    rev-239). blockwalk=no on all of them. The cooking system already
    registers fire (26186) as a cook surface — no conflict; firemaking
    places the loc, cooking lets you use food on it.

XP values match OpenRune one-for-one. OpenRune stores them in
full precision (40.0, 157.5, 303.8, etc.) — no fine-precision
division needed (unlike mining's x10 values).
"""

from dataclasses import dataclass
from typing import Tuple, Optional


# ── data classes ──────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class LogType:
    """One burnable log type.

    sym:      obj.sym name of the log item.
    level:    Firemaking level required.
    xp:       XP awarded on a successful light.
    fire_sym: loc.sym name of the fire object placed on success.
              Default is roving_fire (5249), the standard fire.
    """
    sym: str
    level: int
    xp: float
    fire_sym: str = "roving_fire"


@dataclass(frozen=True, slots=True)
class FiremakingTool:
    """A tool that can light logs.

    name:     human label (for messages / debug).
    items:    tuple of obj.sym names — all item variants that count
              as this tool (e.g. longbow + shortbow of the same tier).
    anim:     seq id for the firemaking animation.
    """
    name: str
    items: Tuple[str, ...]
    anim: int


# ── log table ─────────────────────────────────────────────────────
# Sorted by level, then xp, matching OpenRune's enum order.
# Every sym verified against rev-239 obj.sym + loc.sym.

LOGS = [
    # ── standard logs (fire_sym defaults to roving_fire / 5249) ───
    LogType("logs",             level=1,  xp=40.0),
    LogType("achey_tree_logs",  level=1,  xp=40.0),
    LogType("oak_logs",         level=15, xp=60.0),
    LogType("willow_logs",      level=30, xp=90.0),
    LogType("teak_logs",        level=35, xp=105.0),
    LogType("arctic_pine_log",  level=42, xp=125.0),    # singular!
    LogType("maple_logs",       level=45, xp=135.0),
    LogType("mahogany_logs",    level=50, xp=157.5),
    LogType("yew_logs",         level=60, xp=202.5),
    LogType("magic_logs",       level=75, xp=303.8),
    LogType("redwood_logs",     level=90, xp=350.0),

    # ── coloured / special logs ───────────────────────────────────
    LogType("raids_wood",         level=1, xp=48.0,
            fire_sym="fire"),                       # 26185
    LogType("red_logs",           level=1, xp=50.0,
            fire_sym="red_fire"),                   # 26186
    LogType("green_logs",         level=1, xp=50.0,
            fire_sym="green_fire"),                 # 26575
    LogType("blue_logs",          level=1, xp=50.0,
            fire_sym="blue_fire"),                  # 26576
    LogType("trail_logs_white",   level=1, xp=50.0,
            fire_sym="trail_white_fire"),            # 20000
    LogType("trail_logs_purple",  level=1, xp=50.0,
            fire_sym="trail_purple_fire"),           # 20001
]


# ── tool table ────────────────────────────────────────────────────
# Order matches OpenRune FiremakingTool enum: tinderbox first, then
# bows from weakest to strongest.  Item syms and anim ids all verified
# against rev-239 obj.sym and seq.sym.
#
# The tool search scans inventory for the FIRST match in this list,
# so tinderbox (the most common tool) is checked first.

TOOLS = [
    FiremakingTool(
        "Tinderbox",
        items=("tinderbox",),                              # 590
        anim=733,                                          # human_createfire
    ),
    FiremakingTool(
        "Training bow",
        items=("aide_shortbow",),                          # 9705
        anim=6713,                          # brut_player_firemaking_aide_shortbow
    ),
    FiremakingTool(
        "Bow",
        items=("shortbow", "longbow"),                     # 841, 839
        anim=6714,                          # brut_player_firemaking_shortbow
    ),
    FiremakingTool(
        "Oak bow",
        items=("oak_shortbow", "oak_longbow"),             # 843, 845
        anim=6715,                          # brut_player_firemaking_oak_shortbow
    ),
    FiremakingTool(
        "Willow bow",
        items=("willow_longbow", "willow_shortbow"),       # 847, 849
        anim=6716,                          # brut_player_firemaking_willow_shortbow
    ),
    FiremakingTool(
        "Maple bow",
        items=("maple_longbow", "maple_shortbow"),         # 851, 853
        anim=6717,                          # brut_player_firemaking_maple_shortbow
    ),
    FiremakingTool(
        "Yew bow",
        items=("yew_longbow", "yew_shortbow"),             # 855, 857
        anim=6718,                          # brut_player_firemaking_yew_shortbow
    ),
    FiremakingTool(
        "Magic bow",
        items=("magic_longbow", "magic_shortbow"),         # 859, 861
        anim=6719,                          # brut_player_firemaking_magic_shortbow
    ),
    FiremakingTool(
        "Seercull",
        items=("daganoth_cave_magic_shortbow",),           # 6724
        anim=6720,                          # brut_player_firemaking_daganoth_bow
    ),
]


# ── constants ─────────────────────────────────────────────────────

ASHES_SYM = "ashes"                 # 592 — ground item spawned when fire expires
FIRE_DURATION_TICKS = 200           # OpenRune spawnTemporaryObject(..., 200)
FIRE_LOC_TYPE = 10                  # loc shape for placed fire (OpenRune type arg)
FIRE_LOC_ROTATION = 1               # loc rotation for placed fire

# ── delay / success formula constants ─────────────────────────────
# From OpenRune FiremakingAction.start():
#   level_diff = fm_level - log_level
#   success_pct = level_diff * 7
#   quick_fire window = 1800 ms (~3 game ticks)
#   delay = quick ? 1 : success_pct > rand(100) ? 2 : rand(1..3)*4
QUICK_FIRE_WINDOW_TICKS = 3         # 1800ms ÷ 600ms/tick = 3
LEVEL_DIFF_MULTIPLIER = 7           # success_pct = diff * 7
FAST_DELAY = 2                      # ticks on success roll
SLOW_DELAY_OPTIONS = (4, 8, 12)     # random(1,3) * 4

# ── messages ──────────────────────────────────────────────────────
MSG_ATTEMPT = "You attempt to light the logs."
MSG_LIT = "The fire catches and the logs begin to burn."
MSG_LIT_KINDLING = "The fire catches and the kindlings begin to burn."
MSG_NO_TOOL = "You need a tinderbox to light a fire."
MSG_LEVEL_FMT = "You need a Firemaking level of at least {level} to burn {name}."
MSG_CANT_HERE = "You can't light a fire here."
MSG_BANK = "You can't light fires inside banks."

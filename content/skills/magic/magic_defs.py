"""
content/skills/magic/magic_defs.py — shared Magic types + cross-book
constants (Sitting M1 of the magic port).

PURE DATA. No logic, no engine imports. Same contract as
fletching_defs.py / mining_defs.py: reviewable against the source
tables without reading any code.

Per-book data lives in standard_defs / ancient_defs / lunar_defs /
arceuus_defs; this module only holds the record types they share and
the constants that are identical across all four books.

Sources:
    OpenRune content/skills/magic/spell-teleports/SpellTeleportScript.kt
        (cast anim 714 / end anim 715 / spotanim 111 / height 92 /
         jump delay 4 / action delay 5)
    Zenyte spells/teleports/structures/*.java
        (per-book anims + the home-teleport 5-stage choreography)
    RuneLite Skretzo/shortest-path teleportation_spells_home.tsv
        (home destinations; total duration cross-check)

Ids verified against rev-239 osrs-dumps (symbols/seq.sym,
symbols/spotanim.sym):
    seq  714  human_castteleport          seq  715  human_castteleport_reverse
    seq 4847  aide_drawing_chalk_circle   spot 800  aide_chalk_circle
    seq 4850  aide_sitting_down_crossl…   spot 801  aide_chalk_circle_static
    seq 4853  aide_player_getting_book    spot 802  aide_player_book_get
    seq 4855  aide_reciting_incantation   spot 803  aide_player_book_portal
    seq 4857  aide_player_teleporting     spot 804  aide_player_teleport
Sound 200 is the shared teleport cast synth (OpenRune
synth.teleport_all; Zenyte SoundEffect(200, 10, 0)); the rev-239 dump
carries it unnamed as synth_200. Home stage sounds 193/196/194/195 are
the aide_* set (Zenyte HomeTeleportAction).
"""

from dataclasses import dataclass
from typing import Optional, Tuple

__all__ = [
    "BookFx",
    "HOME_JUMP_OFFSET",
    "HOME_STAGES",
    "SpellTeleport",
    "TELEPORT_ACTION_DELAY",
    "TELEPORT_SOUND",
]


@dataclass(frozen=True)
class SpellTeleport:
    """One castable spellbook teleport.

    sym          spell obj sym (osrs-dumps obj.sym) — resolved to a
                 MagicSpell via MagicSpellRegistry at startup, which
                 supplies component / level / rune costs / cast xp.
    x, z, level  destination tile.
    alt          optional (x, z, level) for the op2 alternate cast
                 (Varrock→GE, Camelot→Seers', Watchtower→Yanille).
    consume_sym  optional extra consumable obj sym taken from the
                 backpack in addition to runes (Ape Atoll banana).
    consume_msg  message sent when consume_sym is missing.
    """
    sym: str
    x: int
    z: int
    level: int = 0
    alt: Optional[Tuple[int, int, int]] = None
    consume_sym: Optional[str] = None
    consume_msg: Optional[str] = None


@dataclass(frozen=True)
class BookFx:
    """Per-spellbook teleport cast presentation.

    end_anim is only set for the standard book (seq 715 plays on
    arrival); the other books reset to idle (seq -1) at the jump.
    """
    anim: int
    spotanim: int
    spotanim_height: int
    jump_delay: int
    end_anim: Optional[int] = None


# Shared cast constants (OpenRune SpellTeleportScript companion object).
TELEPORT_SOUND = 200          # teleport_all
TELEPORT_ACTION_DELAY = 5     # ticks of action_delay set at cast


# ── Home teleport choreography (all four books share it) ─────────────
# Zenyte HomeTeleportAction: five (anim, spotanim, sound) stages, then
# the jump. Stage offsets reproduce Zenyte's processWithDelay rhythm
# (stage 0 now, +5, +8, +11, +14; jump at +16 ≈ 9.6 s), which sits
# inside the 18–23-tick envelope RuneLite's live data records for the
# full animation.
HOME_STAGES = (
    # (tick offset, seq, spotanim, sound)
    (0,  4847, 800, 193),   # draw the chalk circle
    (5,  4850, 801, 196),   # sit down cross-legged
    (8,  4853, 802, 194),   # summon the book
    (11, 4855, 803, 195),   # recite the incantation
    (14, 4857, 804, None),  # rise and teleport
)
HOME_JUMP_OFFSET = 16

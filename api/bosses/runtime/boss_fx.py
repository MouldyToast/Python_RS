# api/bosses/runtime/boss_fx.py — port of OpenRune
# api/bosses/runtime/BossFx.kt (verified against 2026-07-14 shallow clone)
"""BossFx — projectile/spotanim send helpers, plus the projanim name
registry the design doc's RSCM table calls for:

  "projanim.* -> NEW REGISTRY — adopt OpenRune's
   .data/gamevals/projanim.rscm names verbatim (arrow=0, bolt=1,
   magic_spell=6, dragonfire=16, ...) mapped to our PROJ_* tuples"

The name SET below is their projanim.rscm copied verbatim (all 17
entries, same ids); the flight tuples come from their
.data/raw-cache/server/projectiles.toml (sitting 5 — full set). The
four tuples the engine already carried match the toml byte-for-byte,
cross-validating the source.

Kotlin's bossProjectile builds a ProjAnim and hands it to
worldRepo.projAnim; ours computes the flight time through
engine.game.proj_types (rsmod ProjAnim math, already the legacy path's
source of truth) and sends PROJANIM_SPECIFIC_V4 through the canonical
output helper. suppressAttacks ports directly; repeatTick/lob need the
world-queue machinery (sitting 6, Scurrius).
"""

__all__ = [
    "PROJANIM_BY_ID",
    "PROJANIM_BY_NAME",
    "npc_bounds_distance",
    "resolve_projanim",
    "send_npc_projectile",
    "suppress_attacks",
]

from api.player_output.output import _send_proj_anim
from engine.game.proj_types import (
    PROJ_ARROW, PROJ_BOLT, PROJ_MAGIC_SPELL, PROJ_THROWN, proj_end_time,
)

# OpenRune .data/gamevals/projanim.rscm names (name = id) with flight
# tuples from their .data/raw-cache/server/projectiles.toml, copied
# verbatim in our (start_h, end_h, delay, angle, length_adj, progress,
# step_mult) order. Sitting 5 filled the full set: the four the engine
# already carried match the toml byte-for-byte (arrow/bolt/thrown/
# magic_spell — and powered_staves' PROJ_TUMEKENS_SHADOW matches the
# tumekens_shadow row exactly, cross-validating the source).
_PROJANIM_RSCM_IDS = {
    "arrow": 0, "bolt": 1, "chinchompa": 2, "thrown": 3,
    "doublearrow_one": 4, "doublearrow_two": 5, "magic_spell": 6,
    "magic_spell_low": 7, "iban_blast": 8, "vulnerability": 9, "stun": 10,
    "crumble_undead": 11, "enfeeble": 12, "confuse": 13, "bind": 14,
    "tumekens_shadow": 15, "dragonfire": 16,
}

# name -> PROJ_* 7-tuple (start_h, end_h, delay, angle, length_adj,
# progress, step_mult).
PROJANIM_BY_NAME = {
    "arrow": PROJ_ARROW,                    # (163, 146, 41, 15, 5, 11, 5)
    "bolt": PROJ_BOLT,                      # (155, 146, 41, 5, 5, 11, 5)
    "chinchompa": (163, 146, 21, 15, 11, 11, 5),
    "thrown": PROJ_THROWN,                  # (163, 146, 32, 15, 0, 11, 5)
    "doublearrow_one": (163, 146, 41, 5, 5, 11, 5),
    "doublearrow_two": (163, 146, 41, 25, 14, 11, 10),
    "magic_spell": PROJ_MAGIC_SPELL,        # (172, 124, 51, 16, -5, 64, 10)
    "magic_spell_low": (172, 0, 51, 16, -5, 64, 10),
    "iban_blast": (144, 124, 60, 16, -14, 64, 10),
    "vulnerability": (144, 124, 34, 16, 12, 64, 10),
    "stun": (144, 124, 52, 16, -6, 64, 10),
    "crumble_undead": (124, 124, 46, 16, 0, 64, 5),
    "enfeeble": (144, 124, 48, 16, -2, 64, 10),
    "confuse": (144, 124, 61, 16, -15, 64, 10),
    "bind": (180, 0, 75, 16, -29, 64, 10),
    "tumekens_shadow": (250, 124, 56, 32, 16, 40, 10),
    "dragonfire": (43, 31, 51, 15, 5, 250, 10),
}

PROJANIM_BY_ID = {_PROJANIM_RSCM_IDS[n]: t
                  for n, t in PROJANIM_BY_NAME.items()}


def resolve_projanim(name):
    """'projanim.<name>' or bare '<name>' or an rscm id -> PROJ_* tuple.
    A raw tuple passes through as-is (inline override for boss-specific
    flight configs like Jad's high-launch fireball).
    Raises KeyError with a message naming the problem (caller attaches
    the source file)."""
    if isinstance(name, tuple):
        return name
    if isinstance(name, int):
        cfg = PROJANIM_BY_ID.get(name)
        if cfg is None:
            raise KeyError(
                f"projanim id {name} has no PROJ_* flight tuple yet")
        return cfg
    token = name.split(".", 1)[1] if name.startswith("projanim.") else name
    if token not in PROJANIM_BY_NAME:
        raise KeyError(
            f"unknown projanim name {name!r} — the vocabulary is "
            f"OpenRune projanim.rscm ({sorted(_PROJANIM_RSCM_IDS)})")
    return PROJANIM_BY_NAME[token]


def npc_bounds_distance(npc, px, pz):
    """Chebyshev distance to the nearest tile of the NPC footprint —
    verbatim the legacy _npc_swing_projectile flight-distance input."""
    size = npc.size
    nx = min(max(px, npc.cur_x), npc.cur_x + size - 1)
    nz = min(max(pz, npc.cur_z), npc.cur_z + size - 1)
    return max(abs(px - nx), abs(pz - nz))


def send_npc_projectile(session, npc, travel_spot, cfg, *, source_tile=None):
    """Send a projectile and return its flight end cycle."""
    if source_tile is None:
        src_index, src_x, src_z = npc.index + 1, npc.cur_x, npc.cur_z
        dist = npc_bounds_distance(npc, session.cur_x, session.cur_z)
    else:
        src_index = 0
        src_x, src_z = source_tile
        dist = max(abs(session.cur_x - src_x), abs(session.cur_z - src_z))
    end_time = proj_end_time(cfg, dist)
    _send_proj_anim(session, travel_spot, cfg, end_time,
                    src_index, src_x, src_z,
                    -(session.player_index + 1),
                    session.cur_x, session.cur_z, npc.level)
    return end_time


def suppress_attacks(npc, tick, ticks):
    """Kotlin: BossDeps.suppressAttacks. Adaptation: our swing gate is
    npc.action_delay (the legacy tick check in npc_combat_tick), not
    encounter.lastAbilityTick — push that out instead."""
    npc.action_delay = max(npc.action_delay, tick + ticks)

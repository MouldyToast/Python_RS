"""Definition types shared by special-attack and ranged-ammo catalogs."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SpecType:
    name: str
    # --- Multipliers ---
    accuracy_mult: float | None = None  # None = normal, -1.0 = guaranteed hit
    damage_mult: float | None = None     # None = normal (1.0)
    hit_count: int = 1
    effects: tuple[str, ...] = ()
    # --- Player animations (on the attacker) ---
    seq_id: int | None = None            # player attack animation
    player_spotanim_id: int | None = None # glow/effect on player
    # --- Target animations (on the defender) ---
    target_spotanim_id: int | None = None # impact graphic on target
    # --- Projectile (ranged/magic only) ---
    projectile_spotanim_id: int | None = None  # travel visual
    # --- Sound ---
    attack_synth_id: int | None = None   # sound on attack
    impact_synth_id: int | None = None   # sound on hit
    # --- Effect details ---
    defence_drain_pct: int | None = None
    heal_pct: int | None = None
    prayer_restore_pct: int | None = None
    min_hit: int | None = None


@dataclass(frozen=True)
class AmmoProjectile:
    travel_id: int | None = None       # spotanim: arrow/bolt in flight
    launch_id: int | None = None       # spotanim: glow at shooter on release
    double_id: int | None = None       # spotanim: dark bow double-shot launch


@dataclass(frozen=True)
class BoltProc:
    target_spotanim_id: int             # spotanim on target when proc fires
    effect: str                          # effect keyword

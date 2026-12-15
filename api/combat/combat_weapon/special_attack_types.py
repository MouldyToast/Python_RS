"""Definition types for special attacks."""

from collections.abc import Callable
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
class CombatSpecial:
    """Registration owned by a special's combat method."""

    id: str
    item_ids: tuple[int, ...]
    profile: SpecType
    energy_tenths: int
    can_attack: Callable[..., bool]
    attack: Callable[..., bool]
    energy_overrides: tuple[tuple[int, int], ...] = ()

    def __post_init__(self):
        if not self.id or not self.item_ids or not callable(self.attack) or not callable(self.can_attack):
            raise ValueError("Incomplete special registration")
        overrides = dict(self.energy_overrides)
        if len(overrides) != len(self.energy_overrides) or not overrides.keys() <= set(self.item_ids):
            raise ValueError(f"Invalid energy overrides for {self.id}")
        for cost in (self.energy_tenths, *overrides.values()):
            if type(cost) is not int or not 0 <= cost <= 1000:
                raise ValueError(f"Invalid energy cost for {self.id}")

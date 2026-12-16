# OpenRune-Server: or-cache/src/main/kotlin/dev/openrune/types/ObjectServerType.kt
from dataclasses import dataclass, field


@dataclass(slots=True)
class ObjectServerType:
    id: int
    width: int = 1
    length: int = 1
    force_approach_flags: int = 0
    block_walk: int = 2
    block_range: bool = True
    break_route_finding: bool = False
    content_group: int = -1
    category: int = -1
    name: str = ""
    desc: str = ""
    actions: dict[int, str] = field(default_factory=dict)  # One-based operation slots.
    multi_var_bit: int = -1
    multi_varp: int = -1
    multi_default: int = -1
    transforms: tuple[int, ...] | None = None
    params_raw: dict[int, int | str] | None = None
    models: tuple[tuple[int, ...], ...] | None = None

    @property
    def multi_loc(self) -> tuple[int, ...]:
        return self.transforms or ()
